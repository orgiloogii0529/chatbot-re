"""Eval түүвэр (notebook 03b): цэвэрлэх -> embedding -> KMeans -> square root allocation -> бүлэг бүрээс random sample."""
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer

from src import llm_client

# ---------- 1. Цэвэрлэх ----------

# 02-ын masking-ийн placeholder: утгагүй токен
PLACEHOLDER_RE = re.compile(r"\[(?:ORDER_ID|EMAIL|PHONE|NUMBER|ADDRESS)\]")
AGENT_NAME_RE = re.compile(r"\b[Mm]y name is ([A-Z][a-z]+)")
COMPANY_RE = re.compile(r"\bBrownBox\b", re.IGNORECASE)


def agent_names(messages_df):
    agent_text = messages_df.loc[messages_df["speaker_side"] == "agent", "text_masked"]
    return sorted(set(agent_text.str.extract(AGENT_NAME_RE)[0].dropna()))


def clean_text(text, names_re):
    text = PLACEHOLDER_RE.sub(" ", text)
    text = COMPANY_RE.sub(" ", text)
    text = names_re.sub(" ", text)
    text = re.sub(r"\s+([,.!?])", r"\1", text)
    return re.sub(r"\s+", " ", text).strip(" ,")


def clean_messages(messages_df):
    """Мессеж бүрийг цэвэрлэнэ. Текстгүй (зөвхөн event) мессежийг хасна."""
    names = agent_names(messages_df)
    names_re = re.compile(r"\b(?:" + "|".join(map(re.escape, names)) + r")\b") if names else re.compile(r"(?!x)x")
    cleaned = messages_df.copy()
    cleaned["text_clean"] = cleaned["text_masked"].astype(str).map(lambda t: clean_text(t, names_re))
    return cleaned[cleaned["text_clean"].str.strip() != ""].sort_values(["conversation_id", "message_id"]), names


def conversation_documents(cleaned_df, variant):
    """customer: зөвхөн customer мессеж; full: хоёр тал, "Customer:" / "Agent:" угтвартай."""
    if variant == "customer":
        part = cleaned_df[cleaned_df["speaker_side"] == "customer"]
        return part.groupby("conversation_id")["text_clean"].agg("\n".join)
    if variant == "full":
        lines = cleaned_df["speaker_side"].str.capitalize() + ": " + cleaned_df["text_clean"]
        return lines.groupby(cleaned_df["conversation_id"]).agg("\n".join)
    raise ValueError(variant)


# ---------- 2. Embedding ----------

def with_instruction(texts, instruction):
    # Qwen3-Embedding: "Instruct: {task}\nQuery:{text}"
    return [f"Instruct: {instruction}\nQuery:{text}" for text in texts]


def embed_documents(tag, documents, instruction, options, cache_dir, batch_size=16, keep_alive=None):
    """documents: pd.Series (index = conversation_id). L2-normalize хийсэн матриц, cache (.npy)."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    inputs = with_instruction(documents.tolist(), instruction)
    digest = hashlib.sha256(json.dumps([tag, options, inputs], ensure_ascii=False).encode()).hexdigest()[:10]
    path = cache_dir / f"embeddings_{tag.replace(':', '-')}_{digest}.npy"
    if path.exists():
        return np.load(path), path, None
    vectors, tokens, seconds = [], [], 0.0
    for start in range(0, len(inputs), batch_size):
        result = llm_client.embed(tag, inputs[start:start + batch_size], options=options, keep_alive=keep_alive)
        vectors.extend(result["embeddings"])
        tokens.append(result["prompt_tokens"])
        seconds += result["total_s"]
    matrix = np.asarray(vectors, dtype=np.float32)
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    np.save(path, matrix)
    return matrix, path, {"prompt_tokens": int(sum(tokens)), "total_s": seconds}


# ---------- 4. Кластерын агуулга ----------

def class_tfidf_terms(documents, labels, top_n=8, min_df=5):
    """c-TF-IDF: кластер бүрийн бичвэрийг нэг баримт гэж үзээд бусдаас ялгарах үгс."""
    stop_words = sorted(ENGLISH_STOP_WORDS | {"hi", "hello", "thank", "thanks", "okay", "ok", "yes", "sure", "great", "help", "please", "just", "like", "know"})
    vectorizer = CountVectorizer(stop_words=stop_words, token_pattern=r"(?u)\b[a-z]{3,}\b", lowercase=True, min_df=min_df)
    counts = vectorizer.fit_transform(documents)
    terms = np.asarray(vectorizer.get_feature_names_out())
    clusters = np.unique(labels)
    class_counts = np.vstack([np.asarray(counts[labels == c].sum(axis=0)).ravel() for c in clusters]).astype(float)
    tf = class_counts / class_counts.sum(axis=1, keepdims=True)
    idf = np.log(1 + class_counts.sum(axis=1).mean() / class_counts.sum(axis=0))
    scores = tf * idf
    return {c: ", ".join(terms[scores[i].argsort()[::-1][:top_n]]) for i, c in enumerate(clusters)}


# ---------- 5. Хуваарилалт ----------

def sample_size(population, margin, p=0.5, z=1.96):
    """n0 = z^2 p(1-p) / e^2, хязгаартай популяцийн засвар: n = n0 / (1 + (n0 - 1) / N)."""
    n0 = z ** 2 * p * (1 - p) / margin ** 2
    return int(np.ceil(n0 / (1 + (n0 - 1) / population)))


def allocate(sizes, total, method):
    """sizes: pd.Series (кластер -> N_h). proportional: N_h, sqrt: sqrt(N_h), equal: 1. Largest remainder, n_h <= N_h."""
    base = {"proportional": sizes, "sqrt": np.sqrt(sizes), "equal": pd.Series(1.0, index=sizes.index)}[method].astype(float)
    quota = base / base.sum() * total
    allocated = np.floor(quota).astype(int)
    leftover = int(total - allocated.sum())
    allocated[(quota - allocated).sort_values(ascending=False, kind="stable").index[:leftover]] += 1
    if (allocated > sizes).any():
        raise ValueError("хуваарилалт кластерын хэмжээнээс их")
    return allocated


def kish_effective_n(weights):
    weights = np.asarray(weights, dtype=float)
    return weights.sum() ** 2 / (weights ** 2).sum()


def allocation_weights(sizes, allocated):
    # Түүврийн яриа бүрийн жин N_h / n_h
    return np.concatenate([np.full(allocated[c], sizes[c] / allocated[c]) for c in sizes.index if allocated[c] > 0])


# ---------- Gold-оор үнэлэх: давхаргатай түүврийн тооцоо ----------

def stratified_proportion(values, strata, weights, z=1.96):
    """Давхаргатай энгийн санамсаргүй түүврээс популяцийн хувь (жишээ нь accuracy) ба 95% CI.

    values: 0/1, strata: давхарга (cluster x zone), weights: N_h / n_h.
    p = sum W_h p_h,  Var = sum W_h^2 (1 - n_h/N_h) s_h^2 / n_h  (W_h = N_h / N).
    CI: Wilson, effective n = p(1-p) / Var (p нь 0, 1-тэй ойр үед normal-аас найдвартай).
    """
    frame = pd.DataFrame({"v": np.asarray(values, dtype=float), "h": np.asarray(strata), "w": np.asarray(weights, dtype=float)})
    by = frame.groupby("h").agg(n=("v", "size"), p=("v", "mean"), w=("w", "first"))
    if (by["n"] < 2).any():
        raise ValueError("давхарга бүрт >= 2 ажиглалт хэрэгтэй")
    by["N"] = by["w"] * by["n"]
    W = by["N"] / by["N"].sum()
    p = float((W * by["p"]).sum())
    s2 = by["n"] / (by["n"] - 1) * by["p"] * (1 - by["p"])
    var = float((W ** 2 * (1 - by["n"] / by["N"]) * s2 / by["n"]).sum())
    n_eff = p * (1 - p) / var if var > 0 else float(len(frame))
    centre = (p + z ** 2 / (2 * n_eff)) / (1 + z ** 2 / n_eff)
    half = z * np.sqrt(p * (1 - p) / n_eff + z ** 2 / (4 * n_eff ** 2)) / (1 + z ** 2 / n_eff)
    return {"estimate": p, "se": float(np.sqrt(var)), "ci_low": float(max(0.0, centre - half)), "ci_high": float(min(1.0, centre + half)), "n": len(frame), "n_eff": n_eff}


# ---------- Scoring pilot: шинжүүдийн түвшинг хамрах жижиг түүвэр ----------

def level_quotas(frame, attributes, n):
    """Шинж бүрийн түвшин бүрт квот = min(pool дахь тоо, floor(n / түвшний тоо)). NaN түвшин тоологдохгүй."""
    quotas = {}
    for attr in attributes:
        counts = frame[attr].dropna().value_counts()
        per_level = max(1, n // len(counts))
        quotas[attr] = {level: int(min(count, per_level)) for level, count in counts.items()}
    return quotas


def pair_cells(frame, attributes):
    cells = set()
    for i, a in enumerate(attributes):
        for b in attributes[i + 1:]:
            pairs = frame[[a, b]].dropna()
            cells |= {(a, b, x, y) for x, y in zip(pairs[a], pairs[b])}
    return cells


def coverage_report(selected, quotas):
    rows = []
    for attr, levels in quotas.items():
        counts = selected[attr].value_counts()
        for level, quota in levels.items():
            rows.append({"attribute": attr, "level": level, "quota": quota, "selected": int(counts.get(level, 0))})
    report = pd.DataFrame(rows)
    report["deficit"] = (report["quota"] - report["selected"]).clip(lower=0)
    return report


def quota_greedy_select(frame, attributes, n, seed):
    """Квот-хамралтын greedy. Алхам бүрт квотоо хүрээгүй түвшний тоо (шинжээр) хамгийн их нэмэх яриаг,
    тэнцвэл шинэ (шинж, шинж) хосын нүд хамгийн их нэмэхийг, тэнцвэл санамсаргүйгээр сонгоно."""
    rng = np.random.default_rng(seed)
    quotas = level_quotas(frame, attributes, n)
    counts = {attr: {level: 0 for level in levels} for attr, levels in quotas.items()}
    levels = {idx: {attr: row[attr] for attr in attributes if pd.notna(row[attr])} for idx, row in frame.iterrows()}
    row_cells = {idx: pair_cells(frame.loc[[idx]], attributes) for idx in frame.index}
    remaining = list(frame.index)
    chosen, cells = [], set()
    for _ in range(n):
        keys = [
            (sum(1 for attr, level in levels[idx].items() if counts[attr][level] < quotas[attr][level]), len(row_cells[idx] - cells))
            for idx in remaining
        ]
        top = max(keys)
        candidates = [idx for idx, key in zip(remaining, keys) if key == top]
        pick = candidates[rng.integers(len(candidates))]
        for attr, level in levels[pick].items():
            counts[attr][level] += 1
        cells |= row_cells[pick]
        chosen.append(pick)
        remaining.remove(pick)
    selected = frame.loc[chosen]
    report = coverage_report(selected, quotas)
    return selected, {"seed": seed, "deficit": int(report["deficit"].sum()), "pair_cells": len(cells)}
