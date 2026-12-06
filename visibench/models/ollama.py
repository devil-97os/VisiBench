"""Local Qwen3-VL inference through the Ollama daemon."""
import base64
import hashlib
import http.client
import json
import os
import platform
import time
from pathlib import Path

from .adapter import INSTRUCTION, prompt_messages

TAG = "qwen3-vl:4b-instruct-q4_K_M"
CLI_MODEL = "ollama-qwen3-vl-4b"


def request(endpoint, payload=None):
    conn = http.client.HTTPConnection(os.environ.get("VISIBENCH_OLLAMA_HOST", "127.0.0.1"), 11434, timeout=180)
    try:
        body = None if payload is None else json.dumps(payload).encode()
        conn.request("GET" if body is None else "POST", "/api/" + endpoint,
                     body=body, headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        data = json.loads(response.read())
        if response.status != 200 or "error" in data:
            raise RuntimeError(f"Ollama {endpoint}: {data.get('error', response.status)}")
        return data
    except ConnectionRefusedError as exc:
        raise RuntimeError("Start Ollama on localhost:11434 before evaluating.") from exc
    finally:
        conn.close()


from .gpu_guard import exclusive_gpu

@exclusive_gpu
class OllamaVision:
    def __init__(self, max_new_tokens, seed):
        self.options = dict(temperature=0, seed=seed, num_ctx=4096, num_predict=max_new_tokens)
        self.info = None

    def load(self):
        models = request("tags")["models"]
        entry = next((m for m in models if m["name"].casefold() == TAG.casefold()), None)
        if entry is None:
            raise RuntimeError(f"Install the vision model first: ollama pull {TAG}")
        details = request("show", {"model": TAG})
        if ("vision" not in details.get("capabilities", []) or
                details["details"].get("quantization_level") != "Q4_K_M" or details.get("remote_host")):
            raise ValueError("Expected a local Q4_K_M vision model")
        self.environment = dict(ollama=request("version")["version"], os=platform.platform(),
                                python=platform.python_version())
        self.info = dict(model=TAG, revision=entry["digest"], processor={"backend": "ollama",
                         "details": details["details"], "projector": details.get("projector_info")},
                         image_seq_len=None, context=self.options["num_ctx"], neutral_instruction=INSTRUCTION,
                         template="Ollama model chat template",
                         template_sha256=hashlib.sha256(details.get("template","").encode()).hexdigest(),
                         max_new_tokens=self.options["num_predict"], do_sample=False)
        return self

    def get_model_info(self):
        if self.info is None:
            raise RuntimeError("Load the Ollama adapter first")
        return self.info

    def predict(self, image, question):
        self.get_model_info()
        content = prompt_messages(question)[0]["content"][1]["text"]
        start = time.perf_counter()
        encoded = base64.b64encode(Path(image).read_bytes()).decode("ascii")
        self.used_locally = True
        result = request("chat", dict(model=TAG, stream=False, options=self.options,
                         messages=[dict(role="user", content=content, images=[encoded])]))
        if not result.get("done"):
            raise RuntimeError("Incomplete Ollama response")
        return dict(raw_response=result["message"]["content"], latency_seconds=time.perf_counter()-start)

    def predict_batch(self, samples):
        return [self.predict(item.image, item.question) for item in samples]

    def unload(self):
        try:
            if getattr(self,"used_locally",False):
                request("generate", dict(model=TAG,keep_alive=0))
        finally:
            self.used_locally=False
            self.info=None
