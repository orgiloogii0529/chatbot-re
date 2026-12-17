"""Sentiment: мессеж бүрийн score (LLM) -> conversation түвшний нэгтгэл (дүрэм).

Шкал, дүрэм: data/evaluation/sentiment_guideline_v1.md
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score

from src import llm_client

SCORES = [-2, -1, 0, 1, 2]
LABELS = {-2: "Very Negative", -1: "Negative", 0: "Neutral", 1: "Positive", 2: "Very Positive"}
TRAJECTORIES = ["improved", "stable", "worsened"]


# ---------- 1. Мессеж түвшин (LLM) ----------

def load_prompt(path):
    path = Path(path)
    text = path.read_text(encoding="utf-8").strip()
    # Prompt өөрчлөгдвөл cache шинэчлэгдэнэ
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    return {"name": path.stem, "hash": digest, "text": text}


def format_conversation(conv_msgs):
    # conv_msgs: нэг conversation-ийн мессеж, message_id-аар эрэмбэлсэн
    lines = [
        f"[{row.message_id}] {row.speaker_side.upper()}: {row.text_masked}"
        for row in conv_msgs.itertuples()
    ]
    return f"Conversation with {len(lines)} messages:\n\n" + "\n".join(lines)


def build_messages(prompt, conv_msgs):
    return [
        {"role": "system", "content": prompt["text"]},
        {"role": "user", "content": format_conversation(conv_msgs)},
    ]


def build_schema(message_ids):
    # Мессеж бүрийн дугаар заавал байх түлхүүр: тоо, дугаар grammar-аар таарна
    keys = [str(message_id) for message_id in message_ids]
    return {
        "type": "object",
        "properties": {key: {"type": "integer", "enum": SCORES} for key in keys},
        "required": keys,
        "additionalProperties": False,
    }


def parse_scores(content, message_ids):
    # {message_id: score} эсвэл ValueError
    parsed = json.loads(content)
    if not isinstance(parsed, dict):
        raise ValueError("JSON object биш")
    expected = {str(message_id) for message_id in message_ids}
    if set(parsed) != expected:
        raise ValueError(f"түлхүүр таарахгүй: дутуу {sorted(expected - set(parsed))}, илүү {sorted(set(parsed) - expected)}")
    scores = {int(key): value for key, value in parsed.items()}
    bad = {key: value for key, value in scores.items() if value not in SCORES}
    if bad:
        raise ValueError(f"буруу score: {bad}")
    return scores


def score_conversation(tag, prompt, conv_msgs, options, think, keep_alive):
    message_ids = conv_msgs["message_id"].tolist()
    record = {"content": "", "error": "", "prompt_tokens": None, "output_tokens": None, "total_s": None}
    try:
        result = llm_client.chat(
            tag,
            build_messages(prompt, conv_msgs),
            schema=build_schema(message_ids),
            options=options,
            think=think,
            keep_alive=keep_alive,
        )
        record.update({key: result[key] for key in ["content", "prompt_tokens", "output_tokens", "total_s"]})
        parse_scores(result["content"], message_ids)
    except Exception as exc:
        # Алдааг бүртгээд үргэлжлүүлнэ
        record["error"] = f"{type(exc).__name__}: {exc}"
    return record


def run_or_load(model, prompt, messages_df, conversation_ids, run_name, runs_dir, options, think, keep_alive, log_every=25):
    """Conversation бүрийг нэг дуудлагаар. Үр дүнг prompt hash-тай нэрээр cache хийнэ."""
    runs_dir = Path(runs_dir)
    runs_dir.mkdir(parents=True, exist_ok=True)
    # Prompt, options өөрчлөгдвөл шинэ файл
    options_hash = hashlib.sha256(json.dumps(options, sort_keys=True).encode()).hexdigest()[:6]
    path = runs_dir / f"{prompt['name']}_{prompt['hash']}_opt{options_hash}__{model['name']}__{run_name}.csv"
    if path.exists():
        cached = _read_run(path)
        if set(cached["conversation_id"]) == set(conversation_ids):
            return cached, path, True

    grouped = {cid: group for cid, group in messages_df.groupby("conversation_id")}
    # Warm-up: загвар ачаалах хугацааг хэмжилтээс гаргана. Бүх conversation-ийг ажиллуулах үед эхнийхийг давтана
    warmup_id = next((cid for cid in grouped if cid not in set(conversation_ids)), conversation_ids[0])
    score_conversation(model["tag"], prompt, grouped[warmup_id], options, think, keep_alive)

    records = []
    for i, cid in enumerate(conversation_ids, start=1):
        records.append({"conversation_id": cid, **score_conversation(model["tag"], prompt, grouped[cid], options, think, keep_alive)})
        if i % log_every == 0 or i == len(conversation_ids):
            errors = sum(record["error"] != "" for record in records)
            print(f"[{model['name']}] {i}/{len(conversation_ids)}, алдаа {errors}")
    llm_client.unload(model["tag"])

    pd.DataFrame(records).to_csv(path, index=False)
    return _read_run(path), path, False


def _read_run(path):
    # cache, шинэ run хоёр ижил төрөлтэй байна
    run_df = pd.read_csv(path)
    run_df[["content", "error"]] = run_df[["content", "error"]].fillna("")
    return run_df


def predictions_from_run(run_df, messages_df):
    """Run-ийн JSON-ийг мессеж түвшний таамаг болгоно. Алдаатай conversation-ий score NaN."""
    rows = []
    for record in run_df.itertuples():
        conv_msgs = messages_df[messages_df["conversation_id"] == record.conversation_id]
        message_ids = conv_msgs["message_id"].tolist()
        scores = {}
        if record.error == "":
            scores = parse_scores(record.content, message_ids)
        rows += [
            {"conversation_id": record.conversation_id, "message_id": message_id, "pred_score": scores.get(message_id, np.nan)}
            for message_id in message_ids
        ]
    return pd.DataFrame(rows)


# ---------- 1b. Мессеж бүрт тусдаа дуудлага (guide v2, 8-р хэсэг) ----------

MESSAGE_SCHEMA = {
    "type": "object",
    "properties": {"score": {"type": "integer", "enum": SCORES}},
    "required": ["score"],
    "additionalProperties": False,
}
CONTEXT_MODES = ["isolated", "context"]  # A: зөвхөн target, B: өмнөх мессеж + target


def _line(row):
    return f"{row.speaker_side.upper()}: {row.text_masked}"


def build_target_messages(prompt, conv_msgs, position, mode):
    """conv_msgs-ийн position (0-ээс) дахь мессеж target. Хойших мессеж, шошго оролтод орохгүй."""
    rows = list(conv_msgs.itertuples())
    target = f"Target message:\n{_line(rows[position])}"
    if mode == "isolated":
        user = target
    elif mode == "context":
        previous = "\n".join(_line(row) for row in rows[:position]) or "(none)"
        user = f"Previous messages:\n{previous}\n\n{target}"
    else:
        raise ValueError(mode)
    return [
        {"role": "system", "content": prompt["text"]},
        {"role": "user", "content": user},
    ]


def parse_message_score(content):
    parsed = json.loads(content)
    if not isinstance(parsed, dict) or set(parsed) != {"score"} or parsed["score"] not in SCORES:
        raise ValueError(f"буруу хариу: {content[:80]}")
    return parsed["score"]


def score_message(tag, prompt, conv_msgs, position, mode, options, think, keep_alive, max_attempts=2):
    """Нэг мессеж. Алдаа гарвал дахин оролдоно; бүтэлгүй бол score хоосон (Neutral-аар дүүргэхгүй)."""
    record = {"score": None, "attempts": 0, "error": "", "content": "", "prompt_tokens": None, "output_tokens": None, "total_s": 0.0}
    messages = build_target_messages(prompt, conv_msgs, position, mode)
    for attempt in range(1, max_attempts + 1):
        record["attempts"] = attempt
        try:
            result = llm_client.chat(tag, messages, schema=MESSAGE_SCHEMA, options=options, think=think, keep_alive=keep_alive)
            record.update({key: result[key] for key in ["content", "prompt_tokens", "output_tokens"]})
            record["total_s"] += result["total_s"]
            record["score"] = parse_message_score(result["content"])
            record["error"] = ""
            break
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
    return record


def run_messages_or_load(model, prompt, messages_df, conversation_ids, mode, run_name, runs_dir, options, think, keep_alive, log_every=10):
    """Conversation бүрийн мессеж бүрийг тусдаа дуудлагаар. Prompt, options, mode-ийн hash-тай нэрээр cache."""
    runs_dir = Path(runs_dir)
    runs_dir.mkdir(parents=True, exist_ok=True)
    options_hash = hashlib.sha256(json.dumps(options, sort_keys=True).encode()).hexdigest()[:6]
    path = runs_dir / f"{prompt['name']}_{prompt['hash']}_opt{options_hash}_{mode}__{model['name']}__{run_name}.csv"
    if path.exists():
        cached = _read_message_run(path)
        if set(cached["conversation_id"]) == set(conversation_ids):
            return cached, path, True

    grouped = {cid: group.sort_values("message_id") for cid, group in messages_df.groupby("conversation_id")}
    # Warm-up: загвар ачаалах хугацааг хэмжилтээс гаргана
    warmup_id = next((cid for cid in grouped if cid not in set(conversation_ids)), conversation_ids[0])
    score_message(model["tag"], prompt, grouped[warmup_id], 0, mode, options, think, keep_alive)

    records = []
    for i, cid in enumerate(conversation_ids, start=1):
        conv_msgs = grouped[cid]
        for position, message_id in enumerate(conv_msgs["message_id"]):
            record = score_message(model["tag"], prompt, conv_msgs, position, mode, options, think, keep_alive)
            records.append({"conversation_id": cid, "message_id": message_id, **record})
        if i % log_every == 0 or i == len(conversation_ids):
            errors = sum(record["error"] != "" for record in records)
            retries = sum(record["attempts"] > 1 for record in records)
            print(f"[{model['name']} {mode}] {i}/{len(conversation_ids)} conversation, {len(records)} мессеж, алдаа {errors}, retry {retries}")
    llm_client.unload(model["tag"])

    pd.DataFrame(records).to_csv(path, index=False)
    return _read_message_run(path), path, False


def _read_message_run(path):
    run_df = pd.read_csv(path)
    run_df[["content", "error"]] = run_df[["content", "error"]].fillna("")
    return run_df


# ---------- 2. Conversation түвшин (дүрэм) ----------

def _start(customer_scores, rule):
    first_two = customer_scores[:2]
    if rule == "first":
        return customer_scores[0]
    if rule == "first2_nonzero":
        # Эхний 2-оос анхны 0 биш (асуудлаа хэлэх үе), байхгүй бол 0
        return next((score for score in first_two if score != 0), 0)
    raise ValueError(rule)


def _end(customer_scores, rule):
    last_two = customer_scores[-2:]
    if rule == "last":
        return customer_scores[-1]
    if rule == "last2_nonzero":
        # Сүүлийн 2-оос төгсгөлд хамгийн ойр 0 биш, байхгүй бол 0
        return next((score for score in reversed(last_two) if score != 0), 0)
    if rule == "last2_max":
        return max(last_two)
    if rule == "last_nonzero":
        # Бүх customer мессежээс төгсгөлд хамгийн ойр 0 биш (салах ёс, acknowledgment-ийг алгасна)
        return next((score for score in reversed(customer_scores) if score != 0), 0)
    raise ValueError(rule)


def _overall(customer_scores, end, rule):
    if rule == "v1":
        # Guideline v1: E, явцад -2 байсан бол E - 1
        return max(end - (1 if min(customer_scores) == -2 else 0), -2)
    if rule == "end":
        return end
    if rule == "mean_nonzero":
        # Илэрхийлсэн (0 биш) мессежийн дундаж, бүхэл рүү тойруулна
        nonzero = [score for score in customer_scores if score != 0]
        return int(np.clip(np.round(np.mean(nonzero)), -2, 2)) if nonzero else 0
    raise ValueError(rule)


def _agent_overall(agent_scores, rule):
    if min(agent_scores) < 0:
        return min(agent_scores)
    positives = sum(score >= 1 for score in agent_scores)
    if rule == "v1":
        # Guideline v1: +1 мессеж 2 ба түүнээс дээш
        return 1 if positives >= 2 else 0
    if rule == "any":
        return 1 if positives >= 1 else 0
    raise ValueError(rule)


def aggregate_conversation(conv_scores, start_rule="first2_nonzero", end_rule="last2_nonzero", overall_rule="v1", agent_rule="v1"):
    """Нэг conversation-ий мессежийн score -> conversation түвшний талбарууд (дүрмээр).

    conv_scores: message_id-аар эрэмбэлсэн, speaker_side, score баганатай DataFrame.
    """
    customer = conv_scores.loc[conv_scores["speaker_side"] == "customer", "score"].astype(int).tolist()
    agent = conv_scores.loc[conv_scores["speaker_side"] == "agent", "score"].astype(int).tolist()

    start, end = _start(customer, start_rule), _end(customer, end_rule)
    overall = _overall(customer, end, overall_rule)
    trajectory = "improved" if end > start else "worsened" if end < start else "stable"
    agent_overall = _agent_overall(agent, agent_rule)

    return {
        "customer_start": start,
        "customer_end": end,
        "customer_min": min(customer),
        "customer_max": max(customer),
        "customer_mean": float(np.mean(customer)),
        "customer_overall": overall,
        "customer_trajectory": trajectory,
        "agent_overall": agent_overall,
    }


def aggregate(scores_df, score_column="score", **rules):
    """Мессежийн score (conversation_id, message_id, speaker_side, score_column) -> conversation бүрд нэг мөр."""
    rows = []
    ordered = scores_df.sort_values(["conversation_id", "message_id"])
    for cid, group in ordered.groupby("conversation_id"):
        if group[score_column].isna().any():
            # Таамаг алдаатай conversation-ийг нэгтгэхгүй
            continue
        rows.append({"conversation_id": cid, **aggregate_conversation(group.rename(columns={score_column: "score"}), **rules)})
    return pd.DataFrame(rows)


# ---------- 3. Үнэлгээ ----------

def score_metrics(gold, pred):
    """5 ангиллын score: accuracy, macro-F1 (gold-д байгаа ангиллаар), MAE, ±1 дотор, quadratic kappa."""
    gold, pred = pd.Series(gold).astype(int), pd.Series(pred).astype(int)
    present = sorted(set(gold))
    return {
        "n": len(gold),
        "accuracy": accuracy_score(gold, pred),
        "macro_f1": f1_score(gold, pred, labels=present, average="macro", zero_division=0),
        "mae": (gold - pred).abs().mean(),
        "within1": ((gold - pred).abs() <= 1).mean(),
        "kappa_quadratic": cohen_kappa_score(gold, pred, labels=SCORES, weights="quadratic"),
    }


def per_class_recall(gold, pred):
    frame = pd.DataFrame({"gold": pd.Series(gold).astype(int).to_numpy(), "pred": pd.Series(pred).astype(int).to_numpy()})
    return frame.assign(hit=frame["gold"] == frame["pred"]).groupby("gold")["hit"].agg(["mean", "size"]).rename(columns={"mean": "recall", "size": "n"})
