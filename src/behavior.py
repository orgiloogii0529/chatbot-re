"""Agent зан төлөв: agent мессеж бүрийн код (LLM) -> conversation түвшний онцлог (дүрэм).

Код, шинж, дүрэм: data/evaluation/agent_behavior_guideline_v1.md
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score, precision_recall_fscore_support

from src import llm_client
from src.sentiment import format_conversation, load_prompt  # noqa: F401  (notebook-д дахин ашиглана)

CODES = ["APOLOGY", "EMPATHY", "EXPLANATION", "REFUSAL", "ALTERNATIVE", "COMPENSATION", "ACTION_TAKEN", "COMMITMENT", "ESCALATION"]
# шинж -> (эзэн код, боломжит утга)
ATTRIBUTES = {
    "refusal_basis": ("REFUSAL", ["policy", "authority", "operational"]),
    "commitment_actor": ("COMMITMENT", ["self", "other", "unspecified"]),
    "commitment_action": ("COMMITMENT", ["yes", "no"]),
    "commitment_time": ("COMMITMENT", ["yes", "no"]),
    "escalation_mode": ("ESCALATION", ["live", "callback"]),
}
# Шинжээс тооцох мессежийн онцлог. Guideline-ий 3-р хэсгийн шинжээр, шинжилгээний өмнө тогтоосон.
DERIVED = {
    "VAGUE_COMMITMENT": lambda d: d["COMMITMENT"] & (d["commitment_action"] == "no") & (d["commitment_time"] == "no"),
    "CONCRETE_COMMITMENT": lambda d: d["COMMITMENT"] & (d["commitment_action"] == "yes") & (d["commitment_time"] == "yes"),
    "OWNERSHIP": lambda d: d["ACTION_TAKEN"] | (d["COMMITMENT"] & (d["commitment_actor"] == "self") & (d["commitment_action"] == "yes")),
    "POLICY_REFUSAL": lambda d: d["REFUSAL"] & (d["refusal_basis"] == "policy"),
}


# ---------- 1. LLM ----------

def build_schema(agent_ids):
    item = {
        "type": "object",
        "properties": {
            "codes": {"type": "array", "items": {"type": "string", "enum": CODES}, "uniqueItems": True},
            **{name: {"type": "string", "enum": values + [""]} for name, (_, values) in ATTRIBUTES.items()},
        },
        "required": ["codes", *ATTRIBUTES],
        "additionalProperties": False,
    }
    keys = [str(i) for i in agent_ids]
    return {"type": "object", "properties": {k: item for k in keys}, "required": keys, "additionalProperties": False}


def parse_labels(content, agent_ids):
    """{message_id: {"codes": [...], attr: value}} эсвэл ValueError."""
    parsed = json.loads(content)
    expected = {str(i) for i in agent_ids}
    if not isinstance(parsed, dict) or set(parsed) != expected:
        raise ValueError(f"түлхүүр таарахгүй: {sorted(expected ^ set(parsed or {}))}")
    out = {}
    for key, value in parsed.items():
        codes = value.get("codes", [])
        if any(code not in CODES for code in codes):
            raise ValueError(f"буруу код: {codes}")
        out[int(key)] = {"codes": sorted(set(codes)), **{name: value.get(name, "") for name in ATTRIBUTES}}
    return out


def label_conversation(tag, prompt, conv_msgs, options, think, keep_alive, max_attempts=2):
    agent_ids = conv_msgs.loc[conv_msgs["speaker_side"] == "agent", "message_id"].tolist()
    messages = [{"role": "system", "content": prompt["text"]}, {"role": "user", "content": format_conversation(conv_msgs)}]
    record = {"content": "", "error": "", "attempts": 0, "prompt_tokens": None, "output_tokens": None, "total_s": 0.0}
    for attempt in range(1, max_attempts + 1):
        record["attempts"] = attempt
        try:
            result = llm_client.chat(tag, messages, schema=build_schema(agent_ids), options=options, think=think, keep_alive=keep_alive)
            record.update({k: result[k] for k in ["content", "prompt_tokens", "output_tokens"]})
            record["total_s"] += result["total_s"]
            parse_labels(result["content"], agent_ids)
            record["error"] = ""
            break
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
    return record


END_SCHEMA = {
    "type": "object",
    "properties": {"end_score": {"type": "integer", "enum": [-2, -1, 0, 1, 2]}},
    "required": ["end_score"],
    "additionalProperties": False,
}


def parse_end(content):
    parsed = json.loads(content)
    if not isinstance(parsed, dict) or set(parsed) != {"end_score"} or parsed["end_score"] not in [-2, -1, 0, 1, 2]:
        raise ValueError(f"буруу хариу: {content[:80]}")
    return parsed["end_score"]


def label_end(tag, prompt, conv_msgs, options, think, keep_alive, max_attempts=2):
    """Ярианы төгсгөлийн customer-ийн төлөв (-2..2), бүтэн контекстоор (prompts/sentiment_end_v1.md)."""
    messages = [{"role": "system", "content": prompt["text"]}, {"role": "user", "content": format_conversation(conv_msgs)}]
    record = {"content": "", "error": "", "attempts": 0, "prompt_tokens": None, "output_tokens": None, "total_s": 0.0}
    for attempt in range(1, max_attempts + 1):
        record["attempts"] = attempt
        try:
            result = llm_client.chat(tag, messages, schema=END_SCHEMA, options=options, think=think, keep_alive=keep_alive)
            record.update({k: result[k] for k in ["content", "prompt_tokens", "output_tokens"]})
            record["total_s"] += result["total_s"]
            parse_end(result["content"])
            record["error"] = ""
            break
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
    return record


def run_or_load(model, prompt, messages_df, conversation_ids, run_name, runs_dir, options, think, keep_alive, log_every=50, labeler=None):
    """Conversation бүрт нэг дуудлага (labeler: label_conversation эсвэл label_end). Prompt, options-ийн hash-тай нэрээр cache."""
    labeler = labeler or label_conversation
    runs_dir = Path(runs_dir)
    runs_dir.mkdir(parents=True, exist_ok=True)
    options_hash = hashlib.sha256(json.dumps(options, sort_keys=True).encode()).hexdigest()[:6]
    path = runs_dir / f"{prompt['name']}_{prompt['hash']}_opt{options_hash}__{model['name']}__{run_name}.csv"
    if path.exists():
        cached = _read_run(path)
        if set(cached["conversation_id"]) == set(conversation_ids):
            return cached, path, True

    grouped = {cid: g.sort_values("message_id") for cid, g in messages_df.groupby("conversation_id")}
    # Warm-up: загвар ачаалах хугацааг хэмжилтээс гаргана
    labeler(model["tag"], prompt, grouped[conversation_ids[0]], options, think, keep_alive, max_attempts=1)
    records = []
    for i, cid in enumerate(conversation_ids, start=1):
        records.append({"conversation_id": cid, **labeler(model["tag"], prompt, grouped[cid], options, think, keep_alive)})
        if i % log_every == 0 or i == len(conversation_ids):
            print(f"[{model['name']}] {i}/{len(conversation_ids)}, алдаа {sum(r['error'] != '' for r in records)}")
    llm_client.unload(model["tag"])
    pd.DataFrame(records).to_csv(path, index=False)
    return _read_run(path), path, False


def _read_run(path):
    run_df = pd.read_csv(path)
    run_df[["content", "error"]] = run_df[["content", "error"]].fillna("")
    return run_df


def labels_from_run(run_df, messages_df):
    """Run -> agent мессеж бүрийн мөр (gold-той ижил хэлбэр). Алдаатай conversation орохгүй."""
    rows = []
    agent = messages_df[messages_df["speaker_side"] == "agent"]
    for record in run_df.itertuples():
        if record.error:
            continue
        ids = agent.loc[agent["conversation_id"] == record.conversation_id, "message_id"].tolist()
        for mid, value in parse_labels(record.content, ids).items():
            rows.append({"conversation_id": record.conversation_id, "message_id": mid,
                         "codes": "|".join(value["codes"]), **{k: value[k] for k in ATTRIBUTES}})
    return normalize(pd.DataFrame(rows))


# ---------- 2. Хэлбэр, онцлог ----------

def normalize(df):
    """codes ('|') -> код бүрийн bool багана; эзэн код байхгүй шинжийг хоосолно; DERIVED онцлог."""
    df = df.copy()
    df["codes"] = df["codes"].fillna("").astype(str)
    sets = df["codes"].map(lambda s: {c for c in s.split("|") if c})
    for code in CODES:
        df[code] = sets.map(lambda s, c=code: c in s)
    for name, (owner, _) in ATTRIBUTES.items():
        df[name] = df[name].fillna("").astype(str).where(df[owner], "")
    for name, fn in DERIVED.items():
        df[name] = fn(df)
    return df.sort_values(["conversation_id", "message_id"]).reset_index(drop=True)


def load_gold(path):
    return normalize(pd.read_csv(path, dtype={"codes": str}))


FEATURES = CODES + list(DERIVED)


def conversation_features(labels_df):
    """Conversation бүрд онцлог бүр байсан эсэх (any), REFUSAL-ийн тоо."""
    conv = labels_df.groupby("conversation_id")[FEATURES].any()
    conv["REFUSAL_COUNT"] = labels_df.groupby("conversation_id")["REFUSAL"].sum()
    return conv.reset_index()


# ---------- 3. Үнэлгээ ----------

def agreement(a, b, features=FEATURES):
    """Мессеж түвшинд a (жишиг) ба b-ийн тохирол: онцлог бүрийн κ, precision, recall, F1, шинжийн тохирол."""
    merged = a.merge(b, on=["conversation_id", "message_id"], suffixes=("_a", "_b"), validate="one_to_one")
    rows = []
    for f in features:
        x, y = merged[f + "_a"].astype(int), merged[f + "_b"].astype(int)
        p, r, f1, _ = precision_recall_fscore_support(x, y, average="binary", zero_division=0)
        kappa = cohen_kappa_score(x, y) if x.nunique() > 1 or y.nunique() > 1 else np.nan
        rows.append({"feature": f, "n_messages": len(merged), "n_a": int(x.sum()), "n_b": int(y.sum()),
                     "kappa": kappa, "precision": p, "recall": r, "f1": f1})
    for name, (owner, _) in ATTRIBUTES.items():
        both = merged[merged[owner + "_a"] & merged[owner + "_b"]]
        rows.append({"feature": f"{owner}.{name}", "n_messages": len(both), "n_a": len(both), "n_b": len(both),
                     "kappa": cohen_kappa_score(both[name + "_a"], both[name + "_b"]) if both[name + "_a"].nunique() > 1 else np.nan,
                     "accuracy": (both[name + "_a"] == both[name + "_b"]).mean() if len(both) else np.nan})
    return pd.DataFrame(rows)
