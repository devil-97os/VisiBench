"""VisiBench command line interface."""
import argparse, json, logging
from pathlib import Path
from .config import GenerationConfig, SIZES, load_config
from .pipeline import generate
from .validator import validate_dataset

def main(argv=None):
    parser=argparse.ArgumentParser(prog="visibench",description="Deterministic local synthetic chart/table image generation")
    sub=parser.add_subparsers(dest="command",required=True)
    g=sub.add_parser("generate",help="generate a dataset")
    g.add_argument("--config"); g.add_argument("--count",type=int); g.add_argument("--type",dest="visual_type",choices=["mixed","bar","line","pie","table"]); g.add_argument("--difficulty",choices=["easy","medium","hard","mixed"]); g.add_argument("--seed",type=int); g.add_argument("--split",choices=["diagnostic","train","validation","benchmark"]); g.add_argument("--domain"); g.add_argument("--output"); g.add_argument("--resolution",choices=list(SIZES)); g.add_argument("--format",dest="image_format",choices=["png","jpeg","webp"]); g.add_argument("--workers",type=int); g.add_argument("--overwrite",action="store_true"); g.add_argument("--styles",default=None)
    v=sub.add_parser("validate",help="validate a generated dataset"); v.add_argument("--input",required=True)
    q=sub.add_parser("questions",help="generate verified questions from existing images")
    q.add_argument("--input",required=True)
    q.add_argument("--output",required=True)
    q.add_argument("--seed",type=int,default=42)
    q.add_argument("--count",type=int)
    q.add_argument("--preset",choices=["beginner","balanced","advanced"])
    q.add_argument("--questions-per-image",type=int,default=1)
    for flag in ("category","difficulty","visual-type","visual-subtype","domain"):
        q.add_argument("--"+flag,action="append",help="repeat for multiple allowed values")
    q.add_argument("--distribution",type=json.loads,default={},help="JSON object of dimension to weights")
    q.add_argument("--category-distribution",type=json.loads)
    q.add_argument("--overwrite",action="store_true")
    q.add_argument("--conversational",action="store_true")
    sub.add_parser("validate-questions",help="replay and verify a QA export").add_argument("--input",required=True)
    args=parser.parse_args(argv); logging.basicConfig(level=logging.INFO,format="%(levelname)s %(message)s")
    if args.command in ("questions","validate-questions"):
        from .qa.dataset import generate_questions, validate_questions
        try:
            if args.command=="validate-questions":
                report=validate_questions(args.input)
            else:
                filters={"question_category":args.category,"question_difficulty":args.difficulty,
                         "visual_type":args.visual_type,"visual_subtype":args.visual_subtype,"semantic_domain":args.domain}
                if args.category_distribution: args.distribution["question_category"]=args.category_distribution
                report=generate_questions(args.input,args.output,seed=args.seed,count=args.count,
                    per_image=args.questions_per_image,filters={k:v for k,v in filters.items() if v},
                    targets=args.distribution,overwrite=args.overwrite,chat=args.conversational,preset=args.preset)
            print(json.dumps(report,indent=2))
            return 2 if report.get("shortfall") else 0
        except (ValueError,KeyError,OSError) as error:
            parser.exit(1,f"QA error: {error}\n")
    if args.command=="validate":
        errors=validate_dataset(args.input)
        if errors: print("\n".join(errors)); return 1
        print("Dataset records, metadata, and images passed validation."); return 0
    if args.config:
        cfg=load_config(args.config)
        for key in ("count","visual_type","difficulty","seed","split","domain","output","image_format","workers","overwrite","styles"):
            val=getattr(args,key,None)
            if val is not None and (key!="overwrite" or val): setattr(cfg,key,val)
        if args.resolution: cfg.resolution=SIZES[args.resolution]
    else:
        cfg=GenerationConfig(count=args.count or 100,visual_type=args.visual_type or "mixed",difficulty=args.difficulty or "medium",seed=args.seed if args.seed is not None else 42,split=args.split or "train",domain=args.domain or "mixed",output=args.output or "datasets/demo",resolution=SIZES[args.resolution] if args.resolution else (768,512),image_format=args.image_format or "png",workers=args.workers or 1,overwrite=args.overwrite,styles=args.styles or "random")
    report=generate(cfg); print(json.dumps(report,indent=2)); return 0 if report["generated"]==report["requested"] else 2

if __name__=="__main__": raise SystemExit(main())
