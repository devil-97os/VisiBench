"""Local image-and-question inference. Loading and inference are explicitly GPU-only."""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import gc
import time
from PIL import Image
from visibench.common import MODEL, REV, CACHE

INSTRUCTION="Give only the answer requested."
MAX_NEW=24


def prompt_messages(question):
    if not isinstance(question,str) or not question.strip():
        raise ValueError("Question must contain text")
    return [{"role":"user","content":[{"type":"image"},{"type":"text","text":question+"\n"+INSTRUCTION}]}]


@dataclass(frozen=True)
class Input:
    image: Path
    question: str


class ModelAdapter(Protocol):
    def load(self): ...
    def predict(self,image,question): ...
    def predict_batch(self,samples): ...
    def unload(self): ...
    def get_model_info(self): ...


from .gpu_guard import exclusive_gpu

@exclusive_gpu
class SmolVLM:
    def __init__(self,adapter=None,*,max_new_tokens=MAX_NEW,num_beams=1,device="cuda"):
        if max_new_tokens < 1 or num_beams < 1:
            raise ValueError("Generation limits must be positive")
        self.max_new_tokens=max_new_tokens
        self.num_beams=num_beams
        self.device=device
        self.adapter=adapter
        self.model=None
        self.processor=None

    def load(self):
        import torch
        from transformers import AutoProcessor,Idefics3ForConditionalGeneration
        from peft import PeftModel
        if self.device=="cuda" and not torch.cuda.is_available(): raise RuntimeError("Inference requires CUDA")
        source=CACHE if (CACHE/"model.safetensors").is_file() else MODEL
        opts={} if source==CACHE else {"revision":REV}
        self.processor=AutoProcessor.from_pretrained(source,use_fast=False,**opts)
        # Keep a full global view plus detail tiles. Bound the long edge at 768.
        self.processor.image_processor.size={"longest_edge":768}
        self.dtype=torch.float32 if self.device=="cpu" else torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        self.model=Idefics3ForConditionalGeneration.from_pretrained(
            source,dtype=self.dtype,device_map={"":self.device},attn_implementation="sdpa",**opts)
        if self.adapter:
            self.model=PeftModel.from_pretrained(self.model,self.adapter,is_trainable=False)
        self.model.eval()
        return self

    def get_model_info(self):
        return {"model":MODEL,"revision":REV,"processor":self.processor.image_processor.to_dict(),
                "image_seq_len":self.processor.image_seq_len,"max_new_tokens":self.max_new_tokens,"do_sample":False,
                "neutral_instruction":INSTRUCTION,"context":self.model.config.text_config.max_position_embeddings}

    def encode(self,image,messages,generation):
        if self.model is None: raise RuntimeError("Model is not loaded")
        text=self.processor.apply_chat_template(messages,add_generation_prompt=generation,tokenize=False)
        with Image.open(image) as src:
            size=src.size
            rgb=src.convert("RGB")
        data=self.processor(text=text,images=[rgb],return_tensors="pt",truncation=False)
        ids=data["input_ids"]
        visual=int((ids==self.model.config.image_token_id).sum())
        length=ids.shape[1]
        context=self.model.config.text_config.max_position_embeddings
        if not visual or length+(self.max_new_tokens if generation else 0)>context:
            raise ValueError(f"Invalid visual/context length: {visual}, {length}/{context}")
        pixels=data["pixel_values"]
        if visual!=pixels.shape[1]*self.processor.image_seq_len:
            raise ValueError("Image token count differs from the processor's tile layout")
        stats={"original_size":size,"pixel_shape":list(pixels.shape),"tiles":pixels.shape[1],
               "visual_tokens":visual,"text_and_control_tokens":length-visual,"sequence_length":length,
               "splitting":self.processor.image_processor.do_image_splitting}
        return {k:v.to(self.device,dtype=self.dtype if v.is_floating_point() else v.dtype) for k,v in data.items()},stats

    def predict(self,image,question):
        import torch
        from .check_environment import memory
        messages=prompt_messages(question)
        if self.device=="cuda": torch.cuda.synchronize()
        start=time.perf_counter()
        if self.device=="cuda": torch.cuda.reset_peak_memory_stats()
        data,stats=self.encode(image,messages,True)
        with torch.inference_mode():
            output=self.model.generate(**data,max_new_tokens=self.max_new_tokens,num_beams=self.num_beams,do_sample=False,use_cache=True)
        tokens=output[0,data["input_ids"].shape[1]:].tolist()
        response=self.processor.tokenizer.decode(tokens,skip_special_tokens=True,clean_up_tokenization_spaces=False)
        mem=memory() if self.device=="cuda" else {"device":"cpu"}
        return {"raw_response":response,"generated_token_ids":tokens,"latency_seconds":time.perf_counter()-start,
                "memory":mem,"input_stats":stats}

    def predict_batch(self,samples):
        import torch
        if len(samples)<=1:
            return [self.predict(item.image,item.question) for item in samples]
        if self.device=="cuda": torch.cuda.synchronize()
        start=time.perf_counter()
        prompts,images=[],[]
        for item in samples:
            prompts.append(self.processor.apply_chat_template(prompt_messages(item.question),
                           tokenize=False,add_generation_prompt=True))
            with Image.open(item.image) as src:
                images.append([src.convert("RGB")])
        tokenizer=self.processor.tokenizer
        padding_side=tokenizer.padding_side
        try:
            tokenizer.padding_side="left"
            data=self.processor(text=prompts,images=images,padding=True,truncation=False,return_tensors="pt")
        finally:
            tokenizer.padding_side=padding_side
        width=data["input_ids"].shape[1]
        if width+self.max_new_tokens>self.model.config.text_config.max_position_embeddings:
            raise ValueError("Batch exceeds model context")
        tensors={k:v.to(self.device,dtype=self.dtype if v.is_floating_point() else v.dtype) for k,v in data.items()}
        with torch.inference_mode():
            output=self.model.generate(**tensors,max_new_tokens=self.max_new_tokens,num_beams=self.num_beams,
                                       do_sample=False,use_cache=True)
        responses=tokenizer.batch_decode(output[:,width:].tolist(),skip_special_tokens=True,
                                         clean_up_tokenization_spaces=False)
        elapsed=time.perf_counter()-start
        return [dict(raw_response=response,latency_seconds=elapsed,batch_seconds=elapsed) for response in responses]

    def unload(self):
        import torch
        self.model=None
        self.processor=None
        gc.collect()
        torch.cuda.empty_cache()

