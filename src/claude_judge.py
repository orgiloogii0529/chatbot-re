"""Claude API-гаар conversation scoring-ийн лавлах (reference) judge.

Локал загварууд (Ollama) ба хүний үнэлгээтэй харьцуулах гурав дахь judge. Оролт, prompt нь локал загваруудынхтай
яг ижил байна (STEP 01-ийн `input_text`, масктай). Анхаарах:

- Өгөгдөл машинаас гарна. `configs/llm.yaml`-ийн `claude_judge.governance_approved` нь MCST data-governance
  gate-ээр зөвшөөрөгдсөний дараа л `true` болно; түүнээс өмнө API дуудахгүй (`GovernanceError`).
- Claude Opus 5.5 дээр thinking унтрахгүй, temperature/seed байхгүй: хариу бүрэн детерминист биш тул
  хариу бүрийг jsonl cache-д хадгалж, дахин ажиллуулахад cache-ээс уншина.
- Safety classifier татгалзвал (`stop_reason == "refusal"`) server-side `fallbacks: "default"` хүсэлтийг өөр загвараар
  дахин ажиллуулна. Ямар загвар хариулсныг `served_model`-д хадгална: лавлах judge-ийн дүнд холих эсэхээ түүгээр шийднэ.
"""
import hashlib
import json
from pathlib import Path

import anthropic

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class GovernanceError(RuntimeError):
    pass


def score_schema(dimensions):
    """Хэмжээс бүр: score 1-5 эсвэл null, нэг өгүүлбэр шалтгаан, нотолгооны ID (M###, E###)."""
    dimension = {
        "type": "object",
        "properties": {
            "score": {"anyOf": [{"type": "integer", "enum": [1, 2, 3, 4, 5]}, {"type": "null"}]},
            "reason": {"type": "string"},
            "evidence_ids": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["score", "reason", "evidence_ids"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {d: dimension for d in dimensions},
        "required": list(dimensions),
        "additionalProperties": False,
    }


def _hash(value, n=8):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:n]


def run_path(runs_dir, stage, prompt, judge_cfg, schema):
    options = {k: judge_cfg[k] for k in ("model", "effort", "max_tokens")}
    return Path(runs_dir) / f"{stage}__{prompt['name']}_{prompt['hash']}_opt{_hash(options)}_sch{_hash(schema)}__claude.jsonl"


def judge_one(client, judge_cfg, system_prompt, user_text, schema):
    """Нэг дуудлага. Хариуг (парсласан эсвэл алдаатай) dict болгож буцаана."""
    response = client.beta.messages.create(
        model=judge_cfg["model"],
        max_tokens=judge_cfg["max_tokens"],
        betas=[FALLBACK_BETA],
        fallbacks="default",
        output_config={"effort": judge_cfg["effort"], "format": {"type": "json_schema", "schema": schema}},
        system=[{"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user_text}],
    )
    usage = response.usage
    record = {
        "served_model": response.model,
        "stop_reason": response.stop_reason,
        "request_id": response._request_id,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
        "cache_creation_input_tokens": getattr(usage, "cache_creation_input_tokens", 0) or 0,
        "parsed": None,
        "error": "",
    }
    if response.stop_reason == "refusal":
        details = response.stop_details
        record["error"] = f"refusal: {getattr(details, 'category', None)}"
    elif response.stop_reason == "max_tokens":
        record["error"] = "max_tokens: хариу тасарсан"
    else:
        text = next((b.text for b in response.content if b.type == "text"), None)
        if text is None:
            record["error"] = "text block байхгүй"
        else:
            record["parsed"] = json.loads(text)
    return record


def cost_usd(record, price):
    """price: $ / 1M token (configs/llm.yaml-ийн claude_judge.price)."""
    return (
        record["input_tokens"] * price["input"]
        + record["output_tokens"] * price["output"]
        + record["cache_read_input_tokens"] * price["cache_read"]
        + record["cache_creation_input_tokens"] * price["cache_write"]
    ) / 1e6


def run_judge(stage, items, prompt, judge_cfg, schema, runs_dir, make_user_text, client=None, log_every=10):
    """items: [{"key": ...}]. jsonl cache, тасалдвал үргэлжилнэ. Cache-д байгаа нь API дуудахгүй."""
    Path(runs_dir).mkdir(parents=True, exist_ok=True)
    path = run_path(runs_dir, stage, prompt, judge_cfg, schema)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    done = {r["key"] for r in records if not r["error"]}
    todo = [item for item in items if item["key"] not in done]
    if todo and not judge_cfg.get("governance_approved", False):
        raise GovernanceError(
            f"{len(todo)} яриа Claude API руу илгээгдэх гэж байна. MCST data-governance gate-ийн зөвшөөрлийн дараа "
            "configs/llm.yaml-ийн claude_judge.governance_approved-ийг true болгоно."
        )
    client = client or (anthropic.Anthropic() if todo else None)
    records = [r for r in records if not r["error"]]  # алдаатайг дахин асууна
    for i, item in enumerate(todo, start=1):
        try:
            record = judge_one(client, judge_cfg, prompt["text"], make_user_text(item), schema)
        # Түр зуурын алдааг (SDK өөрөө 2 удаа retry хийсний дараа) бичээд үргэлжилнэ; 400/401/403/404 бол зогсоно
        except (anthropic.APIConnectionError, anthropic.RateLimitError, anthropic.InternalServerError, json.JSONDecodeError) as exc:
            record = {"parsed": None, "error": f"{type(exc).__name__}: {exc}"}
        record["key"] = item["key"]
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        records.append(record)
        if i % log_every == 0 or i == len(todo):
            spent = sum(cost_usd(r, judge_cfg["price"]) for r in records if "input_tokens" in r)
            print(f"[{stage} claude] {i}/{len(todo)}, алдаа {sum(bool(r['error']) for r in records)}, ~${spent:.2f}")
    order = {item["key"]: i for i, item in enumerate(items)}
    return sorted((r for r in records if r["key"] in order), key=lambda r: order[r["key"]]), path
