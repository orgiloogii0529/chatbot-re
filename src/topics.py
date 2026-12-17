"""Topic: issue & intent extraction -> discovery -> refinement -> taxonomy (main -> sub) -> assignment + evidence.

Prompt-ууд prompts/topic_*.md. LLM-ийн хариу бүрийг jsonl-д нэмж бичнэ: тасарвал үргэлжилнэ,
prompt / options / оролт өөрчлөгдвөл файлын нэр (hash) өөрчлөгдөж дахин ажиллана.
"""
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score

from src import llm_client
from src.sentiment import load_prompt  # noqa: F401  (notebook эндээс ашиглана)

NONE_LABEL = "None"


class ContextOverflow(RuntimeError):
    """Оролт num_ctx-д багтахгүй: дахин оролдоод нэмэргүй."""


# ---------- Оролт ----------

def format_conversation(conv_msgs):
    # conv_msgs: нэг conversation-ийн мессеж, message_id-аар эрэмбэлсэн. Хоосон мессежийг алгасна.
    rows = conv_msgs[conv_msgs["text_masked"].astype(str).str.strip() != ""]
    return "\n".join(f"{row.speaker_side.upper()}: {row.text_masked}" for row in rows.itertuples())


def conversation_texts(messages_df):
    return {
        cid: format_conversation(group.sort_values("message_id"))
        for cid, group in messages_df.groupby("conversation_id")
    }


def fill(template, **values):
    # str.format биш: харилцан ярианд { } байж болно
    for key, value in values.items():
        placeholder = "{" + key + "}"
        if placeholder not in template:
            raise KeyError(f"prompt-д {placeholder} алга")
        template = template.replace(placeholder, str(value))
    leftover = re.findall(r"\{[a-z_]+\}", template)
    if leftover:
        raise KeyError(f"бөглөөгүй: {leftover}")
    return template


def user_messages(prompt, **values):
    return [{"role": "user", "content": fill(prompt["text"], **values)}]


def topic_list_text(topics, empty="(none yet)"):
    # topics: {label: description}
    if not topics:
        return empty
    return "\n".join(f"- {label}: {description}" for label, description in topics.items())


def issue_text(extraction):
    other = extraction.get("other_issues") or []
    return (
        f"Main issue: {extraction['issue']}\n"
        f"Customer intent: {extraction['intent']}\n"
        f"Other issues: {'; '.join(other) if other else 'none'}"
    )


# ---------- LLM дуудлага ----------

def _hash(value, n=6):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:n]


def run_path(runs_dir, stage, prompt, model, options, inputs):
    """Prompt, options, оролтын hash-тай файлын нэр."""
    return Path(runs_dir) / (
        f"{stage}__{prompt['name']}_{prompt['hash']}_opt{_hash(options)}_in{_hash(inputs)}__{model['name']}.jsonl"
    )


def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _append_jsonl(path, record):
    with Path(path).open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def call(tag, messages, parse, options, think, keep_alive, schema=None, max_attempts=2):
    """Нэг дуудлага. Хариу буруу бол алдааг нь хэлээд дахин асууна. Бүтэлгүй бол parsed = None."""
    # attempt_errors: оролдлого бүрийн алдаа (дахин асуусан шалтгааныг тайланд гаргах)
    record = {"parsed": None, "attempts": 0, "error": "", "attempt_errors": [], "content": "", "prompt_tokens": None, "output_tokens": None, "total_s": 0.0}
    conversation = list(messages)
    for attempt in range(1, max_attempts + 1):
        record["attempts"] = attempt
        try:
            result = llm_client.chat(tag, conversation, schema=schema, options=options, think=think, keep_alive=keep_alive)
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
            record["attempt_errors"].append(record["error"])
            continue
        record.update({key: result[key] for key in ["content", "prompt_tokens", "output_tokens"]})
        record["total_s"] += result["total_s"]
        # Ollama урт оролтыг чимээгүй тасалдаг: prompt + хариу num_ctx-д багтсан эсэх
        if result["prompt_tokens"] + options["num_predict"] > options["num_ctx"]:
            record["error"] = f"ContextOverflow: prompt {result['prompt_tokens']} + num_predict {options['num_predict']} > num_ctx {options['num_ctx']}"
            break
        try:
            if result["output_tokens"] >= options["num_predict"]:
                raise ValueError("the answer was cut off because it was too long")
            record["parsed"] = parse(result["content"])
            record["error"] = ""
            break
        except ValueError as exc:
            record["error"] = f"ValueError: {exc}"
            record["attempt_errors"].append(record["error"])
            conversation = list(messages) + [
                {"role": "assistant", "content": result["content"]},
                {"role": "user", "content": f"Your answer could not be used: {exc}. Answer again and follow the required output format exactly."},
            ]
    return record


def _log(prefix, done, total, records):
    errors = sum(bool(r["error"]) for r in records)
    retries = sum(r["attempts"] > 1 for r in records)
    print(f"[{prefix}] {done}/{total}, алдаа {errors}, retry {retries}")


# ---------- 1. Issue & intent extraction ----------

EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "issue": {"type": "string"},
        "intent": {"type": "string"},
        "other_issues": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
    },
    "required": ["issue", "intent", "other_issues"],
    "additionalProperties": False,
}


def parse_extraction(content):
    parsed = json.loads(content)
    if not str(parsed.get("issue", "")).strip() or not str(parsed.get("intent", "")).strip():
        raise ValueError("issue or intent is empty")
    parsed["other_issues"] = [s for s in parsed.get("other_issues", []) if s.strip()][:2]
    return parsed


def run_independent(stage, items, prompt, model, options, think, keep_alive, runs_dir, make_messages, parse, schema=None, log_every=100):
    """Бие даасан дуудлагууд (extraction, assignment). items: [{"key": ..., ...}]. jsonl cache, үргэлжилнэ."""
    Path(runs_dir).mkdir(parents=True, exist_ok=True)
    inputs = [make_messages(item) for item in items]
    path = run_path(runs_dir, stage, prompt, model, options, inputs)
    records = read_jsonl(path)
    done = {r["key"] for r in records}
    todo = [(item, messages) for item, messages in zip(items, inputs) if item["key"] not in done]
    for i, (item, messages) in enumerate(todo, start=1):
        record = call(model["tag"], messages, lambda c, item=item: parse(c, item), options, think, keep_alive, schema=schema)
        record["key"] = item["key"]
        _append_jsonl(path, record)
        records.append(record)
        if i % log_every == 0 or i == len(todo):
            _log(f"{stage} {model['name']}", len(records), len(items), records)
    if todo:
        llm_client.unload(model["tag"])
    order = {item["key"]: i for i, item in enumerate(items)}
    records = sorted((r for r in records if r["key"] in order), key=lambda r: order[r["key"]])
    return records, path


# ---------- 2, 5. Discovery (incremental: жагсаалт ярианаас ярианд өснө) ----------

def normalize_label(label):
    label = re.sub(r"[`*\[\]\"]", "", str(label)).strip().lower()
    label = re.sub(r"[^a-z0-9&/ ]+", " ", label)
    return re.sub(r"\s+", " ", label).strip()


def _clean(text):
    return re.sub(r"^[\s`*\[\]\"']+|[\s`*\[\]\"']+$", "", text)


_DISCOVERY_RE = re.compile(r"^[\s\-*`]*(EXISTING|NEW)\s*[`*]*\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE)


def parse_discovery(content, existing):
    """-> {"action": "EXISTING"|"NEW", "label", "description"}. existing: {label: description}."""
    match = _DISCOVERY_RE.search(content)
    if not match:
        raise ValueError("no line starting with EXISTING: or NEW:")
    action, rest = match.group(1).upper(), match.group(2).strip().rstrip("`").strip()
    lookup = {normalize_label(label): label for label in existing}
    label, _, description = rest.partition(":")
    label, description = _clean(label), _clean(description)
    if action == "EXISTING":
        key = normalize_label(label) if normalize_label(label) in lookup else normalize_label(rest)
        if key not in lookup:
            raise ValueError(f'"{label}" is not in the current list; use NEW: [Label]: [Description] for a new one')
        return {"action": "EXISTING", "label": lookup[key], "description": existing[lookup[key]]}
    if not label or not description:
        raise ValueError("a NEW topic needs both a label and a one-sentence description")
    if normalize_label(label) in lookup:  # шинэ гэж нэрлэсэн ч жагсаалтад байгаа
        canonical = lookup[normalize_label(label)]
        return {"action": "EXISTING", "label": canonical, "description": existing[canonical]}
    return {"action": "NEW", "label": label, "description": description}


def run_discovery(stage, items, prompt, model, options, think, keep_alive, runs_dir, make_values, list_field, log_every=100):
    """items: [{"key", "group", ...}] дарааллаар. Group бүр өөрийн жагсаалттай (main: нэг group, sub: эцэг topic бүр).

    make_values(item, existing) -> prompt-ийн утгууд (list_field-ээс бусад). jsonl-аас төлөвийг сэргээж үргэлжилнэ.
    """
    Path(runs_dir).mkdir(parents=True, exist_ok=True)
    inputs = [[item["key"], item["group"], make_values(item, {})] for item in items]
    path = run_path(runs_dir, stage, prompt, model, options, inputs)
    records = read_jsonl(path)
    if [r["key"] for r in records] != [item["key"] for item in items[: len(records)]]:
        raise RuntimeError(f"{path.name}: cache-ийн дараалал оролттой таарахгүй")

    state = {}  # group -> {label: description}
    counts = {}  # (group, label) -> n

    def apply(record, group):
        parsed = record["parsed"]
        if parsed is None:
            return
        topics = state.setdefault(group, {})
        topics.setdefault(parsed["label"], parsed["description"])
        counts[(group, parsed["label"])] = counts.get((group, parsed["label"]), 0) + 1

    for record, item in zip(records, items):
        apply(record, item["group"])

    todo = items[len(records):]
    for i, item in enumerate(todo, start=len(records) + 1):
        existing = dict(state.get(item["group"], {}))
        values = {**make_values(item, existing), list_field: topic_list_text(existing)}
        record = call(model["tag"], user_messages(prompt, **values), lambda c, e=existing: parse_discovery(c, e), options, think, keep_alive)
        record.update({"key": item["key"], "group": item["group"]})
        _append_jsonl(path, record)
        records.append(record)
        apply(record, item["group"])
        if i % log_every == 0 or i == len(items):
            _log(f"{stage} {model['name']}", i, len(items), records)
    if todo:
        llm_client.unload(model["tag"])

    candidates = pd.DataFrame(
        [
            {"group": group, "label": label, "description": description, "n": counts.get((group, label), 0)}
            for group, topics in state.items()
            for label, description in topics.items()
        ]
    )
    return records, candidates, path


# ---------- 3. Refinement (merge & deduplicate) ----------

def refine_schema(candidate_labels, min_topics, max_topics):
    return {
        "type": "object",
        "properties": {
            "topics": {
                "type": "array",
                "minItems": min_topics,
                "maxItems": max_topics,
                "items": {
                    "type": "object",
                    "properties": {
                        "label": {"type": "string"},
                        "description": {"type": "string"},
                        "members": {"type": "array", "minItems": 1, "items": {"type": "string", "enum": candidate_labels}},
                    },
                    "required": ["label", "description", "members"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["topics"],
        "additionalProperties": False,
    }


def parse_refinement(content, candidate_labels):
    topics = json.loads(content)["topics"]
    seen = {}
    for topic in topics:
        if not topic["label"].strip() or not topic["description"].strip():
            raise ValueError("every final topic needs a label and a description")
        for member in topic["members"]:
            if member in seen and seen[member] != topic["label"]:
                raise ValueError(f'candidate "{member}" is in more than one final topic ("{seen[member]}", "{topic["label"]}")')
            seen[member] = topic["label"]
    missing = [label for label in candidate_labels if label not in seen]
    if missing:
        raise ValueError("these candidates are not in any final topic's members: " + "; ".join(f'"{m}"' for m in missing))
    labels = [normalize_label(topic["label"]) for topic in topics]
    if len(set(labels)) != len(labels):
        raise ValueError("final topic labels must be unique")
    return topics


def refine(stage, candidates, prompt, model, options, think, keep_alive, runs_dir, level, min_topics, max_topics, scope_note=""):
    """candidates: DataFrame(label, description, n). Нэг дуудлага (+ алдааны тайлбартай retry). JSON cache."""
    Path(runs_dir).mkdir(parents=True, exist_ok=True)
    candidates = candidates.sort_values("n", ascending=False)
    candidate_labels = candidates["label"].tolist()
    values = {
        "level": level,
        "scope_note": scope_note,
        "min_topics": min_topics,
        "max_topics": max_topics,
        "candidates": "\n".join(f"- {row.label} ({row.n}): {row.description}" for row in candidates.itertuples()),
    }
    messages = user_messages(prompt, **values)
    path = run_path(runs_dir, stage, prompt, model, options, messages).with_suffix(".json")
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8")), path
    record = call(
        model["tag"], messages, lambda c: parse_refinement(c, candidate_labels), options, think, keep_alive,
        schema=refine_schema(candidate_labels, min_topics, max_topics), max_attempts=3,
    )
    if record["parsed"] is None:
        raise RuntimeError(f"{stage}: {record['error']}\n{record['content'][:2000]}")
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    return record, path


def member_map(topics):
    # нэгтгэсэн candidate -> эцсийн topic
    return {member: topic["label"] for topic in topics for member in topic["members"]}


# ---------- 4, 6. Assignment + evidence ----------

_ASSIGN_RE = re.compile(r"^\s*[-*]\s*(?P<label>[^:\n]+?)\s*:\s*(?P<rest>.*)$")
_QUOTE_RE = re.compile(r"\(\s*[\"“](?P<quote>.+)[\"”]\s*\)\s*\.?\s*$")


def parse_assignment(content, valid, max_topics, require_quote=True):
    """'- [Label]: explanation ("quote")' мөрүүд -> [{"label", "explanation", "quote"}]. "- None: ..." -> []."""
    lookup = {normalize_label(label): label for label in valid}
    assigned = []
    lines = [line for line in content.strip().splitlines() if _ASSIGN_RE.match(line)]
    if not lines:
        raise ValueError('no line in the format - [Topic Label]: [explanation] ("quote")')
    for line in lines:
        match = _ASSIGN_RE.match(line)
        label, rest = _clean(match.group("label")), match.group("rest").strip()
        if normalize_label(label) == "none":
            if len(lines) == 1:
                return []
            continue
        key = normalize_label(label)
        if key not in lookup:
            raise ValueError(f'"{label}" is not in the validated list; use only the listed labels exactly')
        quote_match = _QUOTE_RE.search(rest)
        quote = quote_match.group("quote").strip() if quote_match else ""
        explanation = rest[: quote_match.start()].strip() if quote_match else rest
        if require_quote and not quote:
            raise ValueError(f'the assignment "{label}" has no ("exact quote from conversation")')
        if lookup[key] not in [a["label"] for a in assigned]:
            assigned.append({"label": lookup[key], "explanation": explanation, "quote": quote})
    if not assigned:
        return []
    if len(assigned) > max_topics:
        raise ValueError(f"assign at most {max_topics} topic(s)")
    return assigned


def _norm_text(text):
    text = str(text).lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text).strip()


def evidence_status(quote, conversation_text):
    """verbatim: бүтнээрээ олдсон; partial: '...'-аар хуваасан хэсэг бүр олдсон; not_found; missing."""
    if not quote or not str(quote).strip():
        return "missing"
    haystack = _norm_text(conversation_text)
    quote = _norm_text(re.sub(r"^(customer|agent)\s*:\s*", "", str(quote).strip(), flags=re.IGNORECASE))
    quote = quote.strip(" .\"'")
    if quote and quote in haystack:
        return "verbatim"
    parts = [p.strip(" .\"'") for p in re.split(r"\.\.\.|…", quote) if p.strip(" .\"'")]
    if len(parts) > 1 and all(p in haystack for p in parts):
        return "partial"
    return "not_found"


def assignments_frame(records, texts):
    """jsonl records -> conversation бүр нэг мөр: primary (эхний) + бүх label, evidence статус."""
    rows = []
    for r in records:
        assigned = r["parsed"]
        row = {"conversation_id": r["key"], "error": r["error"], "attempts": r["attempts"], "prompt_tokens": r["prompt_tokens"]}
        if assigned is None:
            row.update({"labels": None, "primary": None, "n_topics": None})
        else:
            row.update({
                "labels": [a["label"] for a in assigned],
                "primary": assigned[0]["label"] if assigned else NONE_LABEL,
                "n_topics": len(assigned),
                "explanations": [a["explanation"] for a in assigned],
                "quotes": [a["quote"] for a in assigned],
                "evidence": [evidence_status(a["quote"], texts[r["key"]]) for a in assigned],
            })
        rows.append(row)
    return pd.DataFrame(rows)


# ---------- Eval ----------

def primary_metrics(gold, pred):
    gold, pred = pd.Series(gold).astype(str).to_numpy(), pd.Series(pred).astype(str).to_numpy()
    labels = sorted(set(gold))
    return {
        "n": len(gold),
        "accuracy": accuracy_score(gold, pred),
        "macro_f1": f1_score(gold, pred, labels=labels, average="macro", zero_division=0),
        "kappa": cohen_kappa_score(gold, pred),
    }


def set_metrics(gold_sets, pred_sets):
    """Олон label: conversation бүрийн precision / recall / Jaccard-ийн дундаж, set бүтэн таарсан хувь."""
    precision, recall, jaccard, exact = [], [], [], []
    for g, p in zip(gold_sets, pred_sets):
        g, p = set(g), set(p)
        inter = len(g & p)
        precision.append(inter / len(p) if p else 0.0)
        recall.append(inter / len(g) if g else 0.0)
        jaccard.append(inter / len(g | p) if g | p else 1.0)
        exact.append(g == p)
    return {
        "set_precision": float(np.mean(precision)),
        "set_recall": float(np.mean(recall)),
        "set_jaccard": float(np.mean(jaccard)),
        "set_exact": float(np.mean(exact)),
    }
