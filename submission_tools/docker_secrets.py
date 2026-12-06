"""Check image configs and layer files for repository secrets without reporting their values."""
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile

from visibench.models.cloud import credential
values = [credential(provider).encode() for provider in ("gemini", "groq")]


def inspect(tag):
    files = layers = 0
    hits = []
    def check(stream, name):
        tail = b""
        while block := stream.read(1024*1024):
            data = tail + block
            if any(secret in data for secret in values):
                hits.append(name)
            tail = data[-max(map(len, values),default=1):]
    with subprocess.Popen(["docker","save",tag], stdout=subprocess.PIPE) as proc:
        with tarfile.open(fileobj=proc.stdout,mode="r|*") as outer:
            for blob in outer:
                if not blob.isfile(): continue
                source=outer.extractfile(blob)
                with tempfile.SpooledTemporaryFile(max_size=4*1024*1024) as buf:
                    import shutil
                    shutil.copyfileobj(source,buf)
                    buf.seek(0)
                    try: archive=tarfile.open(fileobj=buf,mode="r|*")
                    except tarfile.ReadError:
                        buf.seek(0);check(buf,blob.name);continue
                    with archive:
                        layers+=1
                        for entry in archive:
                            if not entry.isfile():continue
                            files+=1
                            path=PurePosixPath(entry.name)
                            if path.name in (".env",".netrc","id_rsa","id_ed25519") or path.name.endswith(".safetensors"):
                                hits.append(entry.name)
                            check(archive.extractfile(entry),entry.name)
        if proc.wait():raise RuntimeError("docker save failed")
    if not layers or not files:raise RuntimeError("No layers inspected")
    return dict(tag=tag,layers=layers,files=files,configured_key_values_checked=len(values),findings=hits)

if __name__=="__main__":
    reports=[inspect(tag) for tag in sys.argv[1:]]
    print(json.dumps(reports,indent=2))
    if any(row["findings"] for row in reports):raise SystemExit(1)
