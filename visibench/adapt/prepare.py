"""Run with the original image-generation interpreter for byte-identical QA replay."""
from dataset_factory.config import GenerationConfig
from dataset_factory.pipeline import generate
from dataset_factory.qa.dataset import generate_questions, validate_questions, identities
from visibench.common import ROOT, EXP, dump, records


def independent(groups):
    seen = set()
    for name, rows in groups.items():
        keys = {key for row in rows for key in identities(row)}
        if keys & seen:
            raise ValueError(f"Repeated source identities in {name}")
        seen.update(keys)


def main():
    diagnostic = ROOT/"testing/questions"
    qa = records(diagnostic/"questions.jsonl")
    selected = []
    for kind in ("bar","line","pie","table"):
        used = set()
        subset = [r for r in qa if r["visual_type"]==kind]
        for level in ("easy","medium","hard"):
            remaining = [r for r in subset if r["image_sha256"] not in used]
            item = next((r for r in remaining if r["question_difficulty"]==level),remaining[0])
            selected.append(item["sample_id"])
            used.add(item["image_sha256"])
    info = {"diagnostic_ids":selected}
    groups = {"diagnostic":records(ROOT/"testing/dataset/audit_index.jsonl")}
    for p in (ROOT/"datasets/benchmark").rglob("manifest.jsonl"):
        groups[str(p)] = records(p)
    for split,n,seed in [("train",32,781102),("validation",8,781103)]:
        src = EXP/"data"/split
        out = EXP/"data"/(split+"_qa")
        if not src.exists():
            generate(GenerationConfig(count=n+8,visual_type="mixed",difficulty="easy",annotations=True,
                                      split=split,seed=seed,output=str(src),resolution=(768,512)))
        if not out.exists():
            generate_questions(src,out,seed=seed+1000,count=n,per_image=1,chat=True,
                               filters={"question_category":["extraction","comparison"],"question_difficulty":["easy"]})
        check = validate_questions(out)
        rows = records(out/"questions.jsonl")
        if check!={"validated":n,"images":n} or any(r["split"]!=split for r in rows):
            raise ValueError(f"Invalid {split} examples")
        groups[split] = records(src/"manifest.jsonl")
        info[split] = {"qa":out.relative_to(ROOT).as_posix(), "count":n,"source_seed":seed,
                       "ids":[r["sample_id"] for r in rows],"hashes":[r["image_sha256"] for r in rows]}
    independent(groups)
    dump("training_manifest.json",info)
    print("32 training and 8 validation images verified against each other and diagnostic/benchmark identities.")


if __name__=="__main__":
    main()

