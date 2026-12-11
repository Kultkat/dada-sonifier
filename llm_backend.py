"""
llm_backend.py - model-independent LLM access for the Semantic Dada Sonifier.

Talks to any OpenAI-compatible local server (LM Studio, Ollama, llama.cpp ...)
using only the Python standard library. Nothing is hardcoded to one model:
the sonifier "plays" whatever model the machine has loaded.

Detection order for the server:
    1. env DADA_LLM_URL            (e.g. http://localhost:1234/v1)
    2. LM Studio                   http://localhost:1234/v1
    3. Ollama (OpenAI-compatible)  http://localhost:11434/v1

Model choice per role ("talk" = Stage 1 reply, "code" = Stage 2 sound design):
    1. env DADA_TALK_MODEL / DADA_CODE_MODEL
    2. a model that is already loaded (LM Studio reports this)
    3. a name preference (see _PREFS)
    4. the first non-embedding model

chat() returns a Reply with the cleaned answer AND the model's hidden
reasoning (<think> ... </think>), the response time and the model id,
so all of these can be turned into sound.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

_CANDIDATE_URLS = [
    "http://localhost:1234/v1",   # LM Studio
    "http://localhost:11434/v1",  # Ollama
]

# Name fragments, in order of preference, per role (only used when nothing is loaded)
_PREFS = {
    "talk": ["tinyllama", "gemma", "qwen", "llama", "mistral", "phi", "deepseek"],
    "code": ["coder", "codellama", "code", "qwen", "deepseek", "gemma", "llama"],
}

_THINK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)


@dataclass
class Reply:
    text: str = ""        # the answer, reasoning removed (speak / exec this)
    thinking: str = ""    # the model's reasoning, if it produced any
    seconds: float = 0.0  # wall-clock response time
    model: str = ""       # model id that answered
    ok: bool = False


_state = {"url": None, "kind": None, "models": [], "loaded": [], "checked": 0.0}


def _get_json(url, timeout=1.5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _is_embedding(model_id):
    return "embed" in model_id.lower()


def detect(force=False):
    """Find a running server and its models. Cached for 30 s."""
    if not force and time.time() - _state["checked"] < 30 and _state["url"]:
        return _state["url"]
    urls = [os.environ["DADA_LLM_URL"].rstrip("/")] if os.environ.get("DADA_LLM_URL") else []
    urls += _CANDIDATE_URLS
    _state.update(url=None, kind=None, models=[], loaded=[], checked=time.time())
    for base in urls:
        try:
            data = _get_json(base + "/models")
        except Exception:
            continue
        models = [m.get("id", "") for m in data.get("data", []) if m.get("id")]
        models = [m for m in models if not _is_embedding(m)]
        if not models:
            continue
        loaded = []
        kind = "ollama" if ":11434" in base else "openai"
        # LM Studio's native API tells which models are loaded in memory
        try:
            native = _get_json(base.replace("/v1", "") + "/api/v0/models")
            kind = "lmstudio"
            loaded = [m["id"] for m in native.get("data", [])
                      if m.get("state") == "loaded" and m.get("type") != "embeddings"]
        except Exception:
            pass
        _state.update(url=base, kind=kind, models=models, loaded=loaded)
        return base
    return None


def available():
    return detect() is not None


def pick_model(role="talk"):
    if not detect():
        return None
    env = os.environ.get("DADA_CODE_MODEL" if role == "code" else "DADA_TALK_MODEL")
    if env:
        return env
    if _state["loaded"]:
        return _state["loaded"][0]
    for frag in _PREFS.get(role, []):
        for m in _state["models"]:
            if frag in m.lower():
                return m
    return _state["models"][0]


def describe():
    """One line for the startup log / UI."""
    if not detect():
        return "no local LLM server found (heuristics only)"
    t, c = pick_model("talk"), pick_model("code")
    same = " (same model for talk + code)" if t == c else f", code={c}"
    return f"{_state['kind']} at {_state['url']}: talk={t}{same}"


def split_thinking(raw):
    """Separate <think> reasoning from the answer. Handles an unclosed <think>."""
    raw = raw or ""
    thinking = " ".join(m.strip() for m in _THINK_RE.findall(raw))
    answer = _THINK_RE.sub("", raw)
    low = answer.lower()
    if "<think>" in low:                       # cut off mid-thought (token limit)
        i = low.index("<think>")
        thinking = (thinking + " " + answer[i + 7:]).strip()
        answer = answer[:i]
    elif "</think>" in low:                    # some templates omit the opening tag
        i = low.index("</think>")
        thinking = (thinking + " " + answer[:i]).strip()
        answer = answer[i + 8:]
    return answer.strip(), thinking.strip()


def _stream(body, timeout, think_limit):
    """POST a streaming chat request. Returns (answer_raw, reasoning, model_id, cut).
    cut=True means we stopped it because it was still reasoning after think_limit seconds.
    Raises urllib errors."""
    req = urllib.request.Request(
        _state["url"] + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    content, reasoning, model_id = [], [], body["model"]
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:                                   # server-sent events, one per line
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
            except ValueError:
                continue
            model_id = chunk.get("model", model_id)
            delta = ((chunk.get("choices") or [{}])[0].get("delta") or {})
            reasoning.append(delta.get("reasoning_content") or delta.get("reasoning") or "")
            content.append(delta.get("content") or "")
            text_so_far = "".join(content)
            still_thinking = not text_so_far.strip() or (
                "<think>" in text_so_far and "</think>" not in text_so_far)
            if think_limit and still_thinking and time.time() - t0 > think_limit:
                return "".join(content), "".join(reasoning), model_id, True
            if time.time() - t0 > timeout:
                break
    return "".join(content), "".join(reasoning), model_id, False


def chat(role, messages, max_tokens=None, temperature=None, timeout=None):
    """Send a chat request. Never raises; returns Reply(ok=False) on failure.

    Thinking models may reason for up to DADA_THINK_SECONDS (default 15 s);
    if they are still thinking then, the request is stopped and asked again
    with reasoning switched off. The reasoning so far is kept (for the murmur).
    """
    model = pick_model(role)
    if not model:
        return Reply()
    if timeout is None:
        timeout = 180 if role == "code" else 90
    t0 = time.time()
    effort = REASONING_EFFORT.get(role, "")
    # Always leave room for reasoning: the answer length is limited by the prompt.
    budget = (max_tokens + THINKING_BUDGET) if max_tokens else None
    all_thinking, model_id = "", model
    for attempt in range(4):
        body = {"model": model, "messages": messages, "stream": True}
        if budget:
            body["max_tokens"] = budget
        if temperature is not None:
            body["temperature"] = temperature
        if effort and model not in _no_effort_models:
            body["reasoning_effort"] = effort   # how long "thinking" models may think
        limit = THINK_SECONDS if effort != "none" else 0
        try:
            raw, extra, model_id, cut = _stream(body, timeout, limit)
        except urllib.error.HTTPError as e:
            if e.code == 400 and "reasoning_effort" in body:   # server doesn't know it: retry without
                _no_effort_models.add(model)
                continue
            _state["checked"] = 0.0
            return Reply(seconds=time.time() - t0, model=model)
        except Exception:
            _state["checked"] = 0.0  # re-detect next time (server may have restarted)
            return Reply(seconds=time.time() - t0, model=model)
        answer, thinking = split_thinking(raw)
        if extra.strip():
            thinking = (extra.strip() + " " + thinking).strip()
        if thinking:
            _thinking_models.add(model)
            all_thinking = (all_thinking + " " + thinking).strip()
        if answer and not cut:
            break
        # Thought too long (or no answer): ask again without reasoning
        if effort != "none" and model not in _no_effort_models:
            effort = "none"
            continue
        # Empty right after a cut-off: the server may still be cancelling. Wait, try once more.
        if not answer and attempt < 3 and time.time() - t0 < timeout:
            time.sleep(1.0)
            continue
        break
    return Reply(text=answer, thinking=all_thinking, seconds=time.time() - t0,
                 model=model_id, ok=bool(answer))


# Extra tokens allowed for reasoning on top of the answer.
THINKING_BUDGET = int(os.environ.get("DADA_THINKING_TOKENS", "2048"))
# Seconds a model may think before it is asked again without reasoning (live playing!)
THINK_SECONDS = float(os.environ.get("DADA_THINK_SECONDS", "15"))
_thinking_models = set()

# How much "thinking" models may reason, per role (none / low / medium / high, or "" = model default).
# talk: the model's own default - its reasoning becomes the murmur layer.
# code: none - otherwise big models reason so long they never get to writing the code.
REASONING_EFFORT = {
    "talk": os.environ.get("DADA_TALK_REASONING", ""),
    "code": os.environ.get("DADA_CODE_REASONING", "none"),
}
_no_effort_models = set()   # servers/models that rejected reasoning_effort


if __name__ == "__main__":
    # Quick check:  python llm_backend.py "warm ocean sunset"
    import sys
    print(describe())
    prompt = " ".join(sys.argv[1:]) or "warm ocean sunset"
    r = chat("talk", [
        {"role": "system", "content": "Reply with 1-2 short evocative sentences about sounds."},
        {"role": "user", "content": prompt},
    ], max_tokens=120, temperature=0.85)
    print(f"model={r.model} ok={r.ok} {r.seconds:.1f}s")
    print("ANSWER  :", r.text)
    print("THINKING:", (r.thinking[:300] + "...") if len(r.thinking) > 300 else r.thinking)
