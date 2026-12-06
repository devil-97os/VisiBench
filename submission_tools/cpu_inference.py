"""Optional single-image CPU inference with an explicitly supplied local checkpoint."""
import argparse
import hashlib
import json
import os
import platform
import time
from pathlib import Path
from PIL import Image

def main():
    p=argparse.ArgumentParser()
    for name in ("weights","image","output"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--question",required=True)
    a=p.parse_args()
    if not a.weights.is_dir() or a.output.exists():raise ValueError("Supply local weights and a fresh output file")
    os.environ["HF_HUB_OFFLINE"]="1"
    import torch
    from transformers import AutoProcessor,Idefics3ForConditionalGeneration
    from visibench.models.adapter import prompt_messages
    torch.set_num_threads(4)
    start=time.perf_counter()
    processor=AutoProcessor.from_pretrained(a.weights,use_fast=False,local_files_only=True)
    processor.image_processor.size={"longest_edge":768}
    model=Idefics3ForConditionalGeneration.from_pretrained(a.weights,dtype=torch.float32,local_files_only=True).cpu().eval()
    loaded=time.perf_counter()
    prompt=processor.apply_chat_template(prompt_messages(a.question),tokenize=False,add_generation_prompt=True)
    with Image.open(a.image) as im:inputs=processor(text=prompt,images=[im.convert("RGB")],return_tensors="pt",truncation=False)
    with torch.inference_mode():out=model.generate(**inputs,max_new_tokens=24,do_sample=False)
    raw=processor.tokenizer.decode(out[0,inputs.input_ids.shape[1]:],skip_special_tokens=True,clean_up_tokenization_spaces=False)
    r=dict(device="cpu",dtype="float32",threads=4,torch=str(torch.__version__),platform=platform.system(),
           checkpoint_directory_name=a.weights.name,image_sha256=hashlib.sha256(a.image.read_bytes()).hexdigest(),question=a.question,
           raw_response=raw,load_seconds=loaded-start,inference_seconds=time.perf_counter()-loaded,
           parameter_bytes=sum(t.numel()*t.element_size() for t in model.parameters()),sequence_length=inputs.input_ids.shape[1])
    a.output.write_text(json.dumps(r,indent=2),encoding="utf-8")
if __name__=="__main__":main()

