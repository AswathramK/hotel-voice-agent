"""THE BRAIN: Gemma on this Mac (Ollama) or Sarvam 105B. Same instructions for both."""
import json
import re
import threading
import httpx
import config

ACTIONS = ["none", "verify_guest", "confirm_arrival", "change_dates", "cancel_booking",
           "transfer_to_staff", "wrong_number", "end_call"]

SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ACTIONS},
        "new_check_in": {"type": "string"},
        "nights": {"type": "integer"},
        "arrival_time": {"type": "string"},
        "reason": {"type": "string"},
        "language": {"type": "string", "enum": ["en-IN", "ta-IN"]},
        "say": {"type": "string"},
    },
    "required": ["action", "language", "say"],
}

class BrainError(RuntimeError):
    pass

def parse(text):
    """Small models sometimes wrap JSON in other text, so find the object."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON in reply")
    data, _ = json.JSONDecoder().raw_decode(text[start:])
    if not isinstance(data, dict) or data.get("action") not in ACTIONS:
        raise ValueError("bad action")
    data["say"] = str(data.get("say") or "").strip()
    if data.get("language") not in ("en-IN", "ta-IN"):
        data["language"] = "en-IN"
    return data

def local_model():
    if config.LOCAL_MODEL:
        return config.LOCAL_MODEL
    try:
        r = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=5)
        r.raise_for_status()
        names = [m["name"] for m in r.json().get("models", [])]
    except httpx.HTTPError as e:
        raise BrainError("Ollama is not running. Open the Ollama app and try again.") from e
    for n in names:
        if "gemma" in n.lower():
            return n
    raise BrainError(f"No Gemma model found in Ollama. Models installed: {', '.join(names) or 'none'}")

def name():
    return f"{local_model()} (this Mac)" if config.BRAIN == "local" else f"{config.SARVAM_MODEL} (Sarvam cloud)"

last_usage = {"read": 0, "wrote": 0}     # tokens used by the latest reply
verbose = True

def _ollama(messages, limit, schema=SCHEMA):
    r = httpx.post(f"{config.OLLAMA_URL}/api/chat", timeout=180, json={
        "model": local_model(), "messages": messages, "stream": False, "think": False,
        "format": schema, "keep_alive": "30m",
        "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": limit}})
    if r.status_code >= 400:
        raise BrainError(f"Ollama error {r.status_code}: {r.text[:300]}")
    return r.json()

def _ask_local(messages):
    d = _ollama(messages, 400)
    last_usage.update(read=d.get("prompt_eval_count", 0), wrote=d.get("eval_count", 0))
    s = lambda k: d.get(k, 0) / 1e9          # Ollama reports nanoseconds
    if verbose:
        print(f"   Gemma: load {s('load_duration'):.1f}s, read {d.get('prompt_eval_count', 0)} tokens in "
              f"{s('prompt_eval_duration'):.1f}s, wrote {d.get('eval_count', 0)} tokens in {s('eval_duration'):.1f}s", flush=True)
    return d["message"]["content"]

def warm_up(messages):
    """Loads Gemma and lets it read the instructions while the greeting plays."""
    if config.BRAIN != "local":
        return
    def run():
        try:
            _ollama(messages, 1)
        except Exception:
            pass                             # the real request will report any problem
    threading.Thread(target=run, daemon=True).start()

def _ask_sarvam(messages):
    r = httpx.post("https://api.sarvam.ai/v1/chat/completions", timeout=60,
        headers={"api-subscription-key": config.SARVAM_API_KEY},
        json={"model": config.SARVAM_MODEL, "messages": messages, "temperature": 0.2, "max_tokens": 1024,
              "response_format": {"type": "json_schema", "json_schema": {"name": "step", "schema": SCHEMA}}})
    if r.status_code >= 400:
        raise BrainError(f"Sarvam error {r.status_code}: {r.text[:300]}")
    d = r.json()
    u = d.get("usage") or {}
    last_usage.update(read=u.get("prompt_tokens", 0), wrote=u.get("completion_tokens", 0))
    return d["choices"][0]["message"]["content"]

def think(messages):
    ask = _ask_local if config.BRAIN == "local" else _ask_sarvam
    for _ in range(2):
        try:
            text = ask(messages)
        except httpx.HTTPError as e:
            raise BrainError(f"Could not reach the brain: {e}") from e
        try:
            return parse(text)
        except ValueError:
            continue
    raise BrainError("The model did not reply in the expected format twice. Try again.")
