"""CLI for local diagnostic inference, offline scoring and paired comparisons."""
import argparse
import json
from pathlib import Path
from visibench.common import ROOT
from .models.ollama import CLI_MODEL
from .evaluation.comparison import compare
from .evaluation.runner import import_smoke, load_run, rescore, run


def positive(value):
    n=int(value)
    if n<1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return n


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    cloud=sub.add_parser("cloud")
    cloud.add_argument("action",choices=["models","check","run","resume","usage"])
    cloud.add_argument("--provider",choices=["gemini","groq"],default="gemini")
    cloud.add_argument("--model")
    cloud.add_argument("--confirmed-free-only",action="store_true")
    cloud.add_argument("--limits",type=positive,nargs=4,metavar=("RPM","TPM","RPD","TPD"))
    multi=sub.add_parser("leaderboard")
    multi.add_argument("--output",type=Path)
    p=sub.add_parser("run")
    p.add_argument("--resume",type=Path)
    p.add_argument("--dataset",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--model",choices=["smolvlm-500m", CLI_MODEL])
    p.add_argument("--image-mode",choices=("raw","question"))
    p.add_argument("--adapter",type=Path)
    p.add_argument("--seed",type=int)
    p.add_argument("--count",type=positive)
    p.add_argument("--max-new-tokens",type=positive)
    p.add_argument("--num-beams",type=positive)
    p.add_argument("--batch-size",type=positive)
    for key in ("visual-type","category","difficulty"):
        p.add_argument("--"+key,action="append",help="repeat to include multiple values")
    p.add_argument("--exclude-images-from",type=Path,help="exclude image hashes in a previous evaluation panel")
    p=sub.add_parser("rescore")
    p.add_argument("--input",type=Path,required=True)
    p=sub.add_parser("compare")
    for key in ("base","adapted","output"):
        p.add_argument("--"+key,type=Path,required=True)
    p=sub.add_parser("import-smoke")
    p.add_argument("--dataset",type=Path,default=ROOT/"testing/questions")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--adapted",action="store_true")
    a=parser.parse_args(argv)
    if a.cmd=="cloud":
        from visibench.models.cloud import MODELS,discover
        from .evaluation.cloud_run import LIMITS,EXP,run as cloud_run
        if a.action=="models": result=MODELS
        elif a.action=="check":
            available=discover(a.provider)
            result={k:available[k] for k in MODELS[a.provider] if k in available}
        elif a.action=="usage":
            result=json.loads((EXP/(a.provider+"_diagnostic")/"api_usage.json").read_text())
        else:
            cloud_run(a.provider,a.model or MODELS[a.provider][0],a.confirmed_free_only,a.limits or LIMITS[a.provider])
            return
    elif a.cmd=="leaderboard":
        from .evaluation.multimodel import analyze
        result=analyze(a.output)
    elif a.cmd=="compare":
        result=compare(a.base,a.adapted,a.output)["summary"]
    elif a.cmd=="rescore":
        result=rescore(a.input)
    elif a.cmd=="import-smoke":
        result=import_smoke(a.dataset.resolve(),a.output,a.adapted)
    elif a.resume:
        if any(v is not None for k,v in vars(a).items() if k not in {"cmd","resume"}):
            parser.error("resume takes the existing directory only; configuration is sealed")
        protocol=load_run(a.resume)["protocol"]
        if protocol["origin"]!="live":
            parser.error("imports cannot be resumed as live inference")
        result=run(a.resume,protocol["selection"],resume=True)
    else:
        if not a.output or not a.dataset:
            parser.error("--output and --dataset are required for a new run")
        exclude=load_run(a.exclude_images_from)["protocol"]["panel"] if a.exclude_images_from else []
        config=dict(dataset=str(a.dataset.resolve()),model=a.model or "smolvlm-500m",
                    adapter=str(a.adapter.resolve()) if a.adapter else None,seed=42 if a.seed is None else a.seed,
                    count=a.count,max_new_tokens=a.max_new_tokens or 24,num_beams=a.num_beams or 1,batch_size=a.batch_size or 1,
                    visual_type=a.visual_type,category=a.category,difficulty=a.difficulty,
                    exclude_images=sorted({r.get("source_image_sha256",r["image_sha256"]) for r in exclude}))
        if a.image_mode: config["image_mode"]=a.image_mode
        result=run(a.output,config)
    print(json.dumps(result,allow_nan=False))


if __name__=="__main__":
    main()

