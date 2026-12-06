"""Run isolated source edits against baseline-green tests; distinguish test failures from invalid runs."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from submission_tools.demo import save

ROOT=Path(__file__).resolve().parents[1]
# Path, original expression, replacement, existing regression test.
CASES=[
 ("M01","dataset_factory/qa/reference.py","F(str(value))==expected","True","test_questions.py::test_reference_rejects_wrong_answer"),
 ("M02","dataset_factory/qa/calibration.py","100*b/(a+b)","100*b/a","test_submission.py::test_wrong_denominator"),
 ("M03","dataset_factory/qa/registry.py",'owners[key] == row["split"]',"True","test_questions.py::test_persistent_split_binding"),
 ("M04","visibench/evaluation/scoring.py","<= (tol*abs(expected)", "<= (1+tol*abs(expected)","test_evaluation.py::test_score"),
 ("M05","visibench/evaluation/scoring.py","correct = parsed.value is truth","correct = True","test_evaluation.py::test_score"),
 ("M06","visibench/evaluation/metrics.py",'overall_accuracy=counts["correct"]/n if n else None','overall_accuracy=counts["correct"]/valid if valid else None',"test_evaluation.py::test_valid_and_scheduled_denominators"),
 ("M07","dataset_factory/validator.py",'if hashlib.sha256(image.read_bytes()).hexdigest() != record["image_sha256"]:',"if False:","test_audit_regressions.py::test_validation_detects_tampered_image"),
 ("M08","visibench/adapt/pilot.py",'fields=("sample_id","question"', 'fields=("question"',"test_submission.py::test_wrong_association"),
]
def main(out):
    out.mkdir(parents=True,exist_ok=False)
    results=[]
    with TemporaryDirectory() as name:
        tmp=Path(name)
        for folder in ("dataset_factory","visibench","tests"):
            shutil.copytree(ROOT/folder,tmp/folder,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
        def test(testname,tag):
            xml=tmp/(tag+".xml")
            p=subprocess.run([sys.executable,"-B","-m","pytest","-q","tests/"+testname,"--junitxml",str(xml)],cwd=tmp,
                env={**os.environ,"PYTHONPATH":str(tmp),"PYTHONDONTWRITEBYTECODE":"1","VISIBENCH_QA_REGISTRY":str(tmp/"registry.json")},
                capture_output=True,text=True,encoding="utf-8",errors="replace")
            (out/(tag+".log")).write_text(p.stdout.replace(str(tmp),"<temporary workspace>").replace(str(ROOT),"<repository>")+"\n"+p.stderr.replace(str(tmp),"<temporary workspace>").replace(str(ROOT),"<repository>"),encoding="utf-8")
            return p.returncode,[c.attrib["name"] for c in ET.parse(xml).iter("testcase") if c.find("failure") is not None] if xml.exists() else []
        for mid,file,original,broken,target in CASES:
            path=tmp/file
            source=path.read_text(encoding="utf-8")
            baseline,_=test(target,mid+"-baseline")
            state="invalid"
            failures=[]
            code=None
            if baseline==0 and source.count(original)==1:
                try:
                    path.write_text(source.replace(original,broken),encoding="utf-8")
                    code,failures=test(target,mid)
                    state="killed" if code==1 and failures else "survived" if code==0 else "invalid"
                finally:path.write_text(source,encoding="utf-8")
            results.append(dict(id=mid,kind="implementation",file=file,original=original,broken=broken,detector=target,baseline=baseline,exit=code,failed_tests=failures,outcome=state))
        counts={k:sum(r["outcome"]==k for r in results) for k in ("killed","survived","invalid","equivalent")}
        save(out/"results.json",dict(cases=results,counts=counts,score=counts["killed"]/max(1,counts["killed"]+counts["survived"])))
        if counts["invalid"] or counts["survived"]:raise SystemExit(1)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);main(p.parse_args().output)

