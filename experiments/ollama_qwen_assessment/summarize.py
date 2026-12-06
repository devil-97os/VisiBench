"""Summarize the completed assessment without replaying inference."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import shutil
from visibench.common import ROOT, records
from visibench.evaluation.comparison import compare
from visibench.evaluation.storage import read, write, spreadsheet

out=Path(__file__).resolve().parent
baseline=ROOT/"experiments/diagnostic_base"
full=out/"full"
def md(name,lines):
    (out/name).write_text("\n".join(lines)+"\n",encoding="utf-8")
paired=compare(baseline,full,out/"paired")
groups=[read(p/"breakdowns.json") for p in (baseline,full)]
base,q=[read(p/"metrics.json") for p in (baseline,full)]
m=read(full/"experiment.json")
trace=[t["server"] for t in records(out/"full_transport.jsonl")]
rows=records(full/"predictions.jsonl")
for r,t in zip((r for r in rows if not r["error"]),records(out/"full_transport.jsonl"),strict=True):
    assert r["image_sha256"]==t["image_sha256"] and t["prompt"]==r["question"]+"\n"+m["protocol"]["prompt"]["instruction"]
data=ROOT/"testing/questions"
paths={r["sample_id"]:(data/r["image_path"]).resolve() for r in records(data/"questions.jsonl")}
for phase in ("sanity_final","full"):
    entries=records(out/phase/"predictions.jsonl")
    spreadsheet(out/phase/"inspection.csv",[dict(image_path=str(paths[r["sample_id"]]),**r) for r in entries])
seconds=(datetime.fromisoformat(m["finished_at"])-datetime.fromisoformat(m["started_at"])).total_seconds()
tokens=sum(t["eval_count"] for t in trace)
speed=tokens/(sum(t["eval_duration"] for t in trace)/1e9)
resident=read(out/"full_placement.json")["models"]
gpu=next(x for x in resident if x["digest"]==m["protocol"]["model_revision"])
for name in ("experiment.json","predictions.jsonl","predictions.csv","metrics.json","breakdowns.json","raw_predictions.jsonl","inference_inputs.jsonl"):
    shutil.copyfile(full/name,out/name)
write(out/"model_comparison.json",dict(paired=paired,smolvlm=base,qwen=q,
     by_visual_type=[g["visual_type"] for g in groups],wall_seconds=seconds,generated_tokens=tokens,
     generation_tokens_per_second=speed,qwen_resident_bytes=gpu["size_vram"]))
report=["# Experimental Qwen3-VL assessment","",f"Qwen answered {q['correct']}/100 correctly. SmolVLM answered {base['correct']}/100 on the identical ordered panel. Scorer {m['scorer_version']}.",
        "",f"The 12 balanced diagnostic checks scored {read(out/'sanity_final/metrics.json')['correct']}/12. Each transport trace matched the source image SHA-256 and neutral prompt. Red and blue image controls used an identical question. See [control responses](controls.json) and [all sanity responses with paths](sanity_final/inspection.csv).",
        "",f"Ollama {m['protocol']['environment']['ollama']} served Q4_K_M revision `{gpu['digest']}` on llamacpp with a 4096-token context. Temperature 0, seed 42, batch size 1, 24 output tokens. The client sent original image bytes as base64, without resizing. The server advertises a qwen3vl_merger projector, 16-pixel patches and spatial merge size 2. Exact intermediate pixel grids were not returned.",
        "", "| Metric | SmolVLM base | Qwen3-VL |","|---|---:|---:|"]
for k in ("overall_accuracy","validity_rate","invalid_response_rate","failure_rate","latency_mean","latency_median","latency_p95","inference_seconds"):
    report.append(f"| {k} | {base[k]:.3f} | {q[k]:.3f} |")
report.extend(["",f"Rates are fractions and latency is in seconds. Full evaluation wall time from experiment start through scoring was {seconds:.2f} s. Ollama reported {tokens} generated tokens at {speed:.2f} tokens/s during decoding.",
               "",f"Ollama reported {gpu['size_vram']:,} bytes resident in VRAM, equal to its total model allocation. SmolVLM's earlier GPU smoke run measured 970.49 MiB allocated after load using PyTorch. These are different memory counters; a comparable 100-panel high-water mark is unavailable.",
               "","| Group | Samples | SmolVLM correct | Qwen correct |","|---|---:|---:|---:|"])
for axis in ("visual_type","question_category","question_difficulty"):
    for key,g in groups[1][axis].items():
        report.append(f"| {key} | {g['count']} | {groups[0][axis][key]['correct']} | {g['correct']} |")
report+=["","[Individual errors and original images](failure_analysis.md) · [All paired responses](paired/per_sample_comparison.csv) · [Raw transport telemetry](full_transport.jsonl)"]
report+=["","**Recommendation: RETAIN as an additional experimental local benchmark model.** Qwen gained 26 percentage points on this panel, including 25/25 pies and 17/17 extraction questions. Its median latency rose by 0.335 seconds. It scored 2/29 on hard questions and 1/16 on multi-step questions.",
         "", "One request failed with a server-side CUDA out-of-memory error after 12.78 seconds. It remains in the denominator. All 99 completed response traces independently matched the scheduled image and prompt. The telemetry wrapper logged only successful replies, so there is no returned token timing or image hash trace for the failed call. Ollama logged actual image decoding. A device-wide snapshot during the panel showed 4,722/8,151 MiB used and 94% GPU utilization.",
         "", "The initial selector produced an unbalanced pilot. The final sanity set retained the first three eligible images per type and added two line images outside the full panel, reusing ten verified responses. Neither the neutral prompt nor the scorer was adjusted. These diagnostic results do not establish held-out accuracy or isolate the effect of quantization."]
md("assessment_report.md",report)
fail=["# Observable failures","","Every missed question appears below, grouped by the operation requested. A wrong arithmetic result alone cannot distinguish a misread operand from a calculation error.","",
      "| Operation | Image | Question | Full raw response | Verified answer | Status |","|---|---|---|---|---|---|"]
for r in sorted(rows,key=lambda r:r["question_category"]):
    if r["correct"]: continue
    path=paths[r["sample_id"]].relative_to(ROOT).as_posix()
    vals=[r["question_category"],f"[{r['image_id']}](../../{path})",r["question"],r["raw_response"],r["answer"],r["status"]]
    fail.append("| "+" | ".join(str(v).replace("|","\\|").replace("\n","<br>") for v in vals)+" |")
fail.extend(["",f"Server completion reasons: {dict(Counter(t.get('done_reason') for t in trace))}.",
             f"Response statuses: {q['statuses']}."])
fail+=["","The warehouse difference was answered as 59 against 9, and Wheat plus Soy as 273 against 272. Several percentage outputs differed at the requested precision. For a largest downward step, Qwen returned two values (75, 50) when the question requested subject labels (Science, English). In another aggregate comparison it returned Payroll when the requested category was Feb.",
       "", "One answer started a procedure and hit the output limit without giving the requested number. A second invalid answer repeated the displayed choice verbatim, ‘mixed (all other patterns)’. It conveys the keyed choice ‘mixed’, but the frozen parser rejected the extra wording. The published score retains that outcome. No responses received the ambiguous status. The answers reviewed showed no recurring boilerplate or clear fabricated descriptions of nonexistent objects. Wrong labels alone do not establish that the model invented an image feature.",
       "", "The CUDA out-of-memory request is an infrastructure failure. Its blank response carries no evidence about the model’s answer. The same frozen scoring policy was used for both models."]
md("failure_analysis.md",fail)
