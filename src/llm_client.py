"""Ollama HTTP API-ийн жижиг client. Sentiment, topic notebook-ууд дахин ашиглана."""
import json
import os

import requests
import yaml

# load_config() дуудахад шинэчлэгдэнэ
BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
TIMEOUT_S = 900
CONNECT_TIMEOUT_S = 10

# tag -> capabilities (think илгээх эсэхийг шалгахад)
_capabilities = {}


def load_config(path):
    global BASE_URL, TIMEOUT_S
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # OLLAMA_BASE_URL зөвхөн туршилтад. OLLAMA_HOST-ийг уншихгүй (bind хаяг байж болно).
    BASE_URL = (os.environ.get("OLLAMA_BASE_URL") or cfg["ollama_host"]).rstrip("/")
    TIMEOUT_S = cfg.get("request_timeout_s", TIMEOUT_S)
    return cfg


def _request(method, path, payload=None, stream=False):
    response = requests.request(
        method,
        BASE_URL + path,
        json=payload,
        stream=stream,
        timeout=(CONNECT_TIMEOUT_S, TIMEOUT_S),
    )
    if not response.ok:
        # Ollama алдааг {"error": "..."} хэлбэрээр буцаана
        try:
            message = response.json().get("error", response.text)
        except ValueError:
            message = response.text
        raise RuntimeError(f"Ollama {path} HTTP {response.status_code}: {message}")
    return response


def get_version():
    return _request("GET", "/api/version").json()["version"]


def list_local_models():
    return _request("GET", "/api/tags").json().get("models", [])


def pull_model(tag):
    response = _request("POST", "/api/pull", {"model": tag, "stream": True}, stream=True)
    last_status, last_decile = None, -1
    with response:
        for line in response.iter_lines():
            if not line:
                continue
            event = json.loads(line)
            # Татах явцад гарсан алдаа stream дотор ирнэ
            if "error" in event:
                raise RuntimeError(f"Ollama /api/pull {tag}: {event['error']}")
            status = event.get("status", "")
            total, completed = event.get("total"), event.get("completed")
            # Status солигдох бүрд, эсвэл ~10% тутамд хэвлэнэ
            if status != last_status:
                print(f"[{tag}] {status}")
                last_status, last_decile = status, 0
            elif total and completed is not None:
                decile = int(completed / total * 10)
                if decile > last_decile:
                    print(f"[{tag}] {status} {completed / total:.0%} of {total / 1e9:.2f} GB")
                    last_decile = decile
    if last_status != "success":
        raise RuntimeError(f"Ollama /api/pull {tag}: last status '{last_status}'")
    return last_status


def show_model(tag):
    data = _request("POST", "/api/show", {"model": tag}).json()
    details = data.get("details", {})
    model_info = data.get("model_info", {})
    # "<arch>.context_length" түлхүүр
    context_length = next(
        (value for key, value in model_info.items() if key.endswith(".context_length")),
        None,
    )
    capabilities = data.get("capabilities", [])
    _capabilities[tag] = capabilities
    return {
        "family": details.get("family"),
        "parameter_size": details.get("parameter_size"),
        "quantization_level": details.get("quantization_level"),
        "capabilities": capabilities,
        "context_length": context_length,
    }


def loaded_models():
    return [
        {"name": m.get("name"), "size": m.get("size", 0), "size_vram": m.get("size_vram", 0)}
        for m in _request("GET", "/api/ps").json().get("models", [])
    ]


def _per_second(count, seconds):
    return count / seconds if seconds > 0 else 0.0


def chat(tag, messages, schema=None, options=None, think=None, keep_alive=None, top_logprobs=None):
    payload = {"model": tag, "messages": messages, "stream": False}
    # top_logprobs: гаралтын токен бүрийн хамгийн магадлалтай k хувилбар (sampler-ийн penalty-аас өмнөх)
    if top_logprobs:
        payload["logprobs"] = True
        payload["top_logprobs"] = top_logprobs
    if schema is not None:
        payload["format"] = schema
    if options is not None:
        payload["options"] = options
    # think-ийг зөвхөн "thinking" capability-тай загварт илгээнэ
    if think is not None:
        if tag not in _capabilities:
            show_model(tag)
        if "thinking" in _capabilities[tag]:
            payload["think"] = think
    if keep_alive is not None:
        payload["keep_alive"] = keep_alive

    data = _request("POST", "/api/chat", payload).json()

    # Ollama хугацааг наносекундээр буцаана
    load_s = data.get("load_duration", 0) / 1e9
    prompt_s = data.get("prompt_eval_duration", 0) / 1e9
    gen_s = data.get("eval_duration", 0) / 1e9
    prompt_tokens = data.get("prompt_eval_count", 0)
    output_tokens = data.get("eval_count", 0)
    return {
        "content": data.get("message", {}).get("content", ""),
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "load_s": load_s,
        "prompt_s": prompt_s,
        "gen_s": gen_s,
        "total_s": data.get("total_duration", 0) / 1e9,
        "prompt_tps": _per_second(prompt_tokens, prompt_s),
        "gen_tps": _per_second(output_tokens, gen_s),
        "logprobs": data.get("logprobs"),
    }


def unload(tag):
    # keep_alive 0 -> VRAM-аас шууд буулгана
    return _request("POST", "/api/generate", {"model": tag, "keep_alive": 0}).json()


def embed(tag, inputs, options=None, keep_alive=None, truncate=False):
    """/api/embed. truncate=False: num_ctx-ээс урт оролтыг тасдахгүй, алдаа өгнө."""
    payload = {"model": tag, "input": list(inputs), "truncate": truncate}
    if options is not None:
        payload["options"] = options
    if keep_alive is not None:
        payload["keep_alive"] = keep_alive
    data = _request("POST", "/api/embed", payload).json()
    return {
        "embeddings": data["embeddings"],
        "prompt_tokens": data.get("prompt_eval_count", 0),
        "total_s": data.get("total_duration", 0) / 1e9,
    }
