"""Run adversarial configuration and package checks against the built judge image."""
import json
from pathlib import Path
import subprocess
import sys

def main(package):
    checks = []
    def check(label,args):
        command=["docker","run","--rm","--network","none",*args]
        run=subprocess.run(command,capture_output=True,text=True)
        checks.append(dict(case=label,exit=run.returncode,reason=run.stderr.strip().splitlines()[-1:] ))
        if not run.returncode: raise RuntimeError(f"Accepted invalid input: {label}")
    for option,value in [("--count","0"),("--questions-per-image","0"),("--visual-type","scatter"),
                         ("--generator-version","3"),("--difficulty-preset","unknown"),("--output","/root/protected")]:
        check(option,["visibench:judge","demo",option,value])
    for mutation,edit in {
        "missing image":"next((p/'visuals/images').glob('*.png')).unlink()",
        "changed image hash":"edit_jsonl('visuals/manifest.jsonl','image_sha256','0'*64)",
        "missing metadata":"next((p/'visuals/metadata').glob('*.json')).write_text('{}')",
        "invalid reference":"edit_jsonl('qa/questions.jsonl','answer','wrong')"
    }.items():
        code="""import json,shutil,tempfile
from pathlib import Path
from submission_tools.demo import validate
p=Path(tempfile.mkdtemp())/'package'
shutil.copytree('/source',p)
def edit_jsonl(name,key,value):
    f=p/name
    rows=[json.loads(line) for line in f.read_text().splitlines()]
    rows[0][key]=value
    f.write_text(''.join(json.dumps(r)+'\\n' for r in rows))
"""
        check(mutation,["-v",str(Path(package).resolve())+":/source:ro","--entrypoint","python","visibench:judge","-c",code+edit+"\nvalidate(p)"])
    print(json.dumps(checks,indent=2))

if __name__=="__main__": main(sys.argv[1])
