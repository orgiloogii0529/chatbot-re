"""Conversation scoring (notebook 07): prompt, JSON schema, гаралтын шалгалт, тохирлын хэмжүүр."""
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score

# Хэмжээсийн код -> prompt-ийн JSON түлхүүр (rubric v1.0)
DIMENSIONS = {
    "TA": "task_accomplishment",
    "RQ": "response_quality",
    "CU": "context_understanding",
    "DE": "dialogue_efficiency",
    "EP": "empathy_professionalism",
    "CS": "inferred_customer_satisfaction",
}
SCORES = [1, 2, 3, 4, 5]
RESOLUTION_STATUSES = ["resolved", "partially_resolved", "pending", "unresolved", "unknown"]
HANDOFF_STATUSES = ["none_observed", "proposed", "accepted", "reported_completed", "observed_completed", "unknown"]
RUBRIC_VERSION = "1.0"


def load_prompt(system_path, user_path):
    """System + user template. hash нь хоёулангийнх: аль нэг нь өөрчлөгдвөл run cache шинэчлэгдэнэ."""
    system = Path(system_path).read_text(encoding="utf-8").strip()
    user = Path(user_path).read_text(encoding="utf-8").strip()
    digest = hashlib.sha256((system + "\0" + user).encode("utf-8")).hexdigest()[:8]
    name = re.sub(r"_user(_v\d+)$", r"\1", Path(user_path).stem)
    return {"name": name, "hash": digest, "system": system, "user": user}


def fill_user(template, **values):
    # {{key}} хэлбэрийн placeholder. str.format биш: template-д JSON-ий { } байна
    for key, value in values.items():
        placeholder = "{{" + key + "}}"
        if placeholder not in template:
            raise KeyError(f"prompt-д {placeholder} алга")
        template = template.replace(placeholder, str(value))
    leftover = re.findall(r"\{\{[a-z_]+\}\}", template)
    if leftover:
        raise KeyError(f"бөглөөгүй: {leftover}")
    return template


def make_messages(prompt, record):
    """record: STEP 01-ийн мөр (conversation_key, input_text)."""
    return [
        {"role": "system", "content": prompt["system"]},
        {"role": "user", "content": fill_user(
            prompt["user"], conversation_id=record["conversation_key"], conversation_text=record["input_text"])},
    ]


def _dimension_schema():
    return {
        "type": "object",
        "properties": {
            "score": {"enum": [*SCORES, None]},
            "evidence_ids": {"type": "array", "items": {"type": "string"}},
            "reason": {"type": "string"},
        },
        "required": ["score", "evidence_ids", "reason"],
    }


def output_schema():
    """User prompt-ийн бүтэц (түлхүүрийн дараалал ижил). Ollama-д format болгон өгнө."""
    return {
        "type": "object",
        "properties": {
            "conversation_id": {"type": "string"},
            "rubric_version": {"type": "string"},
            "scores": {
                "type": "object",
                "properties": {key: _dimension_schema() for key in DIMENSIONS.values()},
                "required": list(DIMENSIONS.values()),
            },
            "outcome": {
                "type": "object",
                "properties": {
                    "bot_resolution_status": {"enum": RESOLUTION_STATUSES},
                    "overall_resolution_status": {"enum": RESOLUTION_STATUSES},
                    "handoff_status": {"enum": HANDOFF_STATUSES},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                    "reason": {"type": "string"},
                },
                "required": ["bot_resolution_status", "overall_resolution_status", "handoff_status", "evidence_ids", "reason"],
            },
        },
        "required": ["conversation_id", "rubric_version", "scores", "outcome"],
    }


def check_output(data, record):
    """Prompt-ийн дүрмийн зөрчлүүд (жагсаалт). Schema-гаар баталгаажихгүй зүйлсийг кодоор шалгана."""
    problems = []
    valid_ids = {item["id"] for item in record["items"]}
    if data.get("conversation_id") != record["conversation_key"]:
        problems.append(f'conversation_id must be "{record["conversation_key"]}"')
    if data.get("rubric_version") != RUBRIC_VERSION:
        problems.append(f'rubric_version must be "{RUBRIC_VERSION}"')
    scores = data.get("scores") or {}
    for key in DIMENSIONS.values():
        item = scores.get(key)
        if not isinstance(item, dict):
            problems.append(f"scores.{key} is missing")
            continue
        score, ids = item.get("score"), item.get("evidence_ids") or []
        if score not in [*SCORES, None] or isinstance(score, bool):
            problems.append(f"scores.{key}.score must be an integer 1-5 or null")
        unknown = [i for i in ids if i not in valid_ids]
        if unknown:
            problems.append(f"scores.{key}.evidence_ids contains IDs that are not in the conversation: {unknown}")
        # Дүрэм 17: null биш оноо бүрт нотолгооны ID, шалтгаан
        if score is not None and not ids:
            problems.append(f"scores.{key} has a score but no evidence_ids")
        if score is not None and not str(item.get("reason", "")).strip():
            problems.append(f"scores.{key} has a score but no reason")
    outcome = data.get("outcome") or {}
    for field, allowed in [("bot_resolution_status", RESOLUTION_STATUSES), ("overall_resolution_status", RESOLUTION_STATUSES),
                           ("handoff_status", HANDOFF_STATUSES)]:
        if outcome.get(field) not in allowed:
            problems.append(f"outcome.{field} must be one of {allowed}")
    unknown = [i for i in outcome.get("evidence_ids") or [] if i not in valid_ids]
    if unknown:
        problems.append(f"outcome.evidence_ids contains IDs that are not in the conversation: {unknown}")
    return problems


def parse_output(content, record):
    """topics.call-д: буруу бол ValueError (алдааг загварт хэлж дахин асууна)."""
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(f"the answer is not valid JSON ({exc})") from exc
    problems = check_output(data, record)
    if problems:
        raise ValueError("; ".join(problems))
    return data


def flatten(data):
    """Нэг гаралт -> {TA, TA_ids, TA_reason, ..., bot_resolution_status, ...}."""
    row = {}
    for code, key in DIMENSIONS.items():
        item = data["scores"][key]
        row[code] = item["score"]
        row[f"{code}_ids"] = ";".join(item["evidence_ids"])
        row[f"{code}_reason"] = item["reason"]
    outcome = data["outcome"]
    for field in ["bot_resolution_status", "overall_resolution_status", "handoff_status"]:
        row[field] = outcome[field]
    row["outcome_ids"] = ";".join(outcome["evidence_ids"])
    row["outcome_reason"] = outcome["reason"]
    return row


def alpha_interval(a, b):
    """Krippendorff α (interval), 2 үнэлэгч, хоёулаа утгатай нэгжүүд."""
    a, b = pd.Series(a, dtype=float), pd.Series(b, dtype=float)
    ok = a.notna().to_numpy() & b.notna().to_numpy()
    a, b = a[ok].to_numpy(), b[ok].to_numpy()
    values = np.concatenate([a, b])
    if len(values) < 2 or values.std() == 0:
        return np.nan
    expected = np.mean((values[:, None] - values[None, :]) ** 2) * len(values) / (len(values) - 1)
    return 1 - np.mean((a - b) ** 2) / expected


def agreement(pred, ref):
    """pred (загвар) ба ref (лавлах): оноо 1-5, NaN = null. Хоёулаа утгатай нэгжүүд дээр."""
    pred, ref = pd.Series(pred, dtype=float).reset_index(drop=True), pd.Series(ref, dtype=float).reset_index(drop=True)
    ok = pred.notna() & ref.notna()
    p, r = pred[ok].astype(int), ref[ok].astype(int)
    diff = p - r
    single = p.nunique() < 2 or r.nunique() < 2
    return {
        "n": int(ok.sum()),
        "null (загвар)": int(pred.isna().sum()),
        "null (лавлах)": int(ref.isna().sum()),
        "яг таарсан": (diff == 0).mean() if ok.any() else np.nan,
        "±1 дотор": (diff.abs() <= 1).mean() if ok.any() else np.nan,
        "QWK": cohen_kappa_score(p, r, weights="quadratic", labels=SCORES) if ok.sum() > 1 and not single else np.nan,
        "Spearman": spearmanr(p, r).statistic if ok.sum() > 2 and not single else np.nan,
        "α (interval)": alpha_interval(pred, ref),
        "bias (загвар − лавлах)": diff.mean() if ok.any() else np.nan,
        "MAE": diff.abs().mean() if ok.any() else np.nan,
    }
