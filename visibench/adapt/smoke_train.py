"""A 12-update, single-GPU supervised LoRA feasibility experiment."""
import gc
import hashlib
import math
import random
import re
import time
import torch
from peft import LoraConfig, get_peft_model, get_peft_model_state_dict
from safetensors.torch import load_file
from visibench.common import ROOT, EXP, MODEL, REV, dump, read, records
from visibench.evaluation.storage import write, append
from visibench.models.adapter import SmolVLM, prompt_messages
from visibench.models.check_environment import memory

SETTINGS=dict(rank=8,alpha=16,dropout=.05,batch_size=1,accumulation=4,steps=12,lr=1e-4,seed=731,
              optimizer="AdamW",gradient_checkpointing=True,use_cache=False)


def convert(row):
    user,assistant=row["messages"]
    if user["role"]!="user" or assistant["role"]!="assistant" or not isinstance(assistant["content"],str):
        raise ValueError("Expected one user turn and one plain assistant answer")
    parts=user["content"]
    if [p["type"] for p in parts]!=["image","text"] or not assistant["content"].strip():
        raise ValueError("Expected exactly one image, question and nonempty answer")
    return prompt_messages(parts[1]["text"]),assistant["content"]


def answer_labels(full,prefix,active,image_id,end_id):
    if not torch.equal(full[:,:prefix.shape[1]],prefix):
        raise ValueError("Official prompt is not an exact token prefix")
    start=prefix.shape[1]
    stops=(full[0,start:]==end_id).nonzero()
    if not stops.numel(): raise ValueError("Missing assistant end delimiter")
    stop=start+int(stops[0,0])
    labels=torch.full_like(full,-100)
    labels[:,start:stop]=full[:,start:stop]
    labels.masked_fill_(active==0,-100)
    chosen=labels!=-100
    if not chosen.any() or chosen[:,:start].any() or chosen[full==image_id].any() or chosen[active==0].any():
        raise ValueError("Answer supervision mask invariant failed")
    return labels


def batch(engine,folder,row):
    turns,answer=convert(row)
    image=folder/row["image"]
    prefix,_=engine.encode(image,turns,True)
    prompt_ids=prefix["input_ids"]
    del prefix
    turns.append({"role":"assistant","content":answer})
    data,stats=engine.encode(image,turns,False)
    tokenizer=engine.processor.tokenizer
    data["labels"]=answer_labels(data["input_ids"],prompt_ids,data["attention_mask"],
                                  engine.model.config.image_token_id,tokenizer.convert_tokens_to_ids("<end_of_utterance>"))
    targets=data["labels"][data["labels"]!=-100].tolist()
    decoded=tokenizer.decode(targets,skip_special_tokens=False,clean_up_tokenization_spaces=False).strip()
    if decoded!=answer or set(targets)&set(tokenizer.all_special_ids):
        raise ValueError(f"Assistant label decode mismatch: {decoded!r}, expected {answer!r}")
    stats.update(supervised_tokens=len(targets),prompt_tokens=prompt_ids.shape[1],decoded_targets=decoded)
    return data,stats


def digest(named_parameters):
    h=hashlib.sha256()
    for name,p in named_parameters:
        h.update(name.encode())
        h.update(p.detach().cpu().contiguous().view(torch.uint8).numpy().tobytes())
    return h.hexdigest()


def targets(model):
    found=[n for n,m in model.named_modules() if isinstance(m,torch.nn.Linear)
           and re.fullmatch(r"model\.text_model\.layers\.\d+\.self_attn\.(q_proj|v_proj)",n)]
    if len(found)!=2*model.config.text_config.num_hidden_layers:
        raise ValueError(f"Unexpected language attention layout: {found}")
    return found


def saved_equal(model,folder):
    state=get_peft_model_state_dict(model)
    disk=load_file(str(folder/"adapter_model.safetensors"))
    if state.keys()!=disk.keys() or any(not torch.equal(p.detach().cpu(),disk[k]) for k,p in state.items()):
        raise ValueError("In-memory adapter differs from safetensors file")


def load_split(split):
    spec=read("training_manifest.json")[split]
    folder=ROOT/spec["qa"]
    truth=records(folder/"questions.jsonl")
    rows=records(folder/"conversations.jsonl")
    if len(rows)!=spec["count"] or [r["sample_id"] for r in truth]!=spec["ids"]:
        raise ValueError("Training manifest alignment error")
    for r,c,sha in zip(truth,rows,spec["hashes"],strict=True):
        prompt,answer=convert(c)
        if (r["split"]!=split or c["image"]!=r["image_path"] or r["display_answer"]!=answer
              or prompt!=prompt_messages(r["question"]) or hashlib.sha256((folder/c["image"]).read_bytes()).hexdigest()!=sha):
            raise ValueError("Source conversation or image changed")
    return folder,rows


def train(engine, *, output=EXP, datasets=None, settings=None, curriculum=False, checkpoint=None):
    conf=dict(SETTINGS, **(settings or {}))
    rng=random.Random(conf["seed"])
    torch.manual_seed(conf["seed"])
    train_dir,train_rows=datasets["train"] if datasets else load_split("train")
    val_dir,val_rows=datasets["validation"] if datasets else load_split("validation")
    module_names=targets(engine.model)
    engine.model.requires_grad_(False)
    config=LoraConfig(r=conf["rank"],lora_alpha=conf["alpha"],lora_dropout=conf["dropout"],
                      target_modules=module_names,bias="none",task_type="CAUSAL_LM")
    engine.model=get_peft_model(engine.model,config)
    model=engine.model
    model.peft_config["default"].base_model_name_or_path=MODEL
    model.peft_config["default"].revision=REV
    model.config.use_cache=False
    model.config.text_config.use_cache=False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False})
    model.train()
    frozen=[(n,p) for n,p in model.named_parameters() if not p.requires_grad]
    active=[(n,p) for n,p in model.named_parameters() if p.requires_grad]
    if not active or any(".lora_" not in n for n,p in active):
        raise ValueError("Expected exclusively trainable LoRA tensors")
    before=digest(frozen)
    initial=digest(active)
    count=sum(p.numel() for _,p in active)
    total=count+sum(p.numel() for _,p in frozen)
    write(output/"training_config.json",{**conf,"total_params":total,"trainable_params":count,"trainable_percent":100*count/total,
         "target_modules":module_names,"dtype":str(engine.dtype),"model":MODEL,"revision":REV,"processor":engine.get_model_info(),
         "frozen_groups":["vision encoder","connector","base text model including embeddings","language head"]})
    opt=torch.optim.AdamW([p for _,p in active],lr=conf["lr"])
    scaler=torch.amp.GradScaler("cuda",enabled=engine.dtype==torch.float16)
    history=output/"training_history.jsonl"
    history.unlink(missing_ok=True)
    (output/"mask_checks.jsonl").unlink(missing_ok=True)
    order=[]
    peak_f=peak_b=peak_r=0
    start=time.perf_counter()
    for step in range(conf["steps"]):
        if (output/"cancel").exists(): raise InterruptedError("Cancelled at optimizer boundary")
        opt.zero_grad(set_to_none=True)
        losses=[]
        for micro in range(conf["accumulation"]):
            if not order:
                order=list(range(len(train_rows)))
                if curriculum and step*conf["accumulation"]+micro<len(train_rows):
                    order.reverse()
                else:
                    rng.shuffle(order)
            idx=order.pop()
            data,stats=batch(engine,train_dir,train_rows[idx])
            append(output/"mask_checks.jsonl",dict(step=step+1,index=idx,**stats))
            torch.cuda.reset_peak_memory_stats()
            with torch.autocast("cuda",dtype=engine.dtype):
                loss=model(**data,use_cache=False).loss
            if not loss.isfinite(): raise FloatingPointError("Nonfinite training loss")
            mem=memory()
            peak_f=max(peak_f,mem["peak_allocated"])
            peak_r=max(peak_r,mem["peak_reserved"])
            losses.append(loss.item())
            torch.cuda.reset_peak_memory_stats()
            scaler.scale(loss/conf["accumulation"]).backward()
            mem=memory()
            peak_b=max(peak_b,mem["peak_allocated"])
            peak_r=max(peak_r,mem["peak_reserved"])
            del loss,data
        scaler.unscale_(opt)
        norm=torch.nn.utils.clip_grad_norm_([p for _,p in active],1.,error_if_nonfinite=True).item()
        if not norm or any(p.grad is not None for _,p in frozen): raise ValueError("Invalid gradient flow")
        scaler.step(opt)
        scaler.update()
        peak_r=max(peak_r,memory()["peak_reserved"])
        append(output/"training_history.jsonl",dict(step=step+1,loss=sum(losses)/len(losses),micro_losses=losses,
                                             grad_norm=norm,epoch=(step+1)*conf["accumulation"]/len(train_rows),
                                             allocated=memory()["peak_allocated"],reserved=memory()["peak_reserved"],elapsed_seconds=time.perf_counter()-start))
        print("step",step+1,"loss",sum(losses)/len(losses),flush=True)
        if checkpoint and checkpoint(step+1,engine): break
    duration=time.perf_counter()-start
    final=digest(active)
    final_base=digest(frozen)
    if before!=final_base or initial==final: raise ValueError("Parameter digest check failed")
    model.eval()
    val=[]
    with torch.inference_mode(),torch.autocast("cuda",dtype=engine.dtype):
        for row in val_rows:
            data,_=batch(engine,val_dir,row)
            val.append(model(**data,use_cache=False).loss.item())
    if not all(map(math.isfinite,val)): raise ValueError("Nonfinite validation loss")
    folder=output/"adapter"
    model.save_pretrained(folder,safe_serialization=True,save_embedding_layers=False)
    saved_equal(model,folder)
    return {"train_seconds":duration,"validation_example_mean_loss":sum(val)/len(val),"validation_losses":val,
            "frozen_digest_before":before,"frozen_digest_after":final_base,"adapter_digest_before":initial,
            "adapter_digest_after":final,"adapter_bytes":(folder/"adapter_model.safetensors").stat().st_size,
            "peak_forward_allocated":peak_f,"peak_backward_allocated":peak_b,"peak_reserved":peak_r}


def main():
    before=memory()
    engine=SmolVLM().load()
    after=memory()
    report=train(engine)
    engine.unload()
    gc.collect()
    torch.cuda.empty_cache()
    dump("memory_report.json",{**report,"before_load":before,"after_load":after,"after_cleanup":memory()})


if __name__=="__main__":
    main()

