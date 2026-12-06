import json
import sys
from pathlib import Path
from .inference import local_predict

if __name__=="__main__":
    args=json.load(sys.stdin)
    args["path"]=Path(args["path"])
    try: result=local_predict(**args)
    except Exception as exc:
        msg=str(exc)
        result={"error":"CUDA out of memory" if "out of memory" in msg.lower() else
                "GPU busy with another local VisiBench job" if "GPU busy" in msg else "Local inference process failed"}
    print(json.dumps(result))

