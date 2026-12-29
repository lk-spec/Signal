"""Offline MiniLM inference, weighted retrieval and duplicate-aware reranking."""

from functools import lru_cache
from pathlib import Path
import numpy as np
from sklearn.preprocessing import normalize
from sklearn.feature_extraction.text import TfidfVectorizer


@lru_cache(maxsize=1)
def runtime():
    from tokenizers import Tokenizer
    import onnxruntime as ort

    base = (
        Path(__file__).resolve().parents[1]
        / "models/node_modules/@xcidos/genesis-memory-model"
    )
    t = Tokenizer.from_file(str(base / "tokenizer.json"))
    t.enable_padding()
    t.enable_truncation(max_length=256)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    return t, ort.InferenceSession(
        str(base / "onnx/model.onnx"), opts, providers=["CPUExecutionProvider"]
    )


def encode(texts):
    tok, session = runtime()
    result = []
    for start in range(0, len(texts), 16):
        batch = tok.encode_batch(texts[start : start + 16])
        ids = np.array([b.ids for b in batch], dtype=np.int64)
        mask = np.array([b.attention_mask for b in batch], dtype=np.int64)
        hidden = session.run(
            None,
            {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
            },
        )[0]
        result.append(
            normalize(
                (hidden * mask[:, :, None]).sum(axis=1)
                / mask.sum(axis=1, keepdims=True)
            )
        )
    return np.vstack(result).astype(np.float32)


def rank(texts, vectors, q, query_vector, mode="hybrid", distances=None, k=8):
    if not texts:
        return []
    try:
        tf = TfidfVectorizer(
            stop_words="english", ngram_range=(1, 2), sublinear_tf=True
        )
        x = tf.fit_transform(texts)
        lexical = (x @ tf.transform([q]).T).toarray().ravel()
    except ValueError:
        lexical = np.zeros(len(texts))
    dense = vectors @ query_vector if distances is None else 1 - np.asarray(distances)
    semantic = np.where(dense >= 0.32, dense, 0)
    scores = {
        "keyword": lexical,
        "neural": semantic,
        "hybrid": 0.35 * lexical + 0.65 * semantic,
    }[mode]
    pool = list(np.argsort(-scores, kind="stable")[:40])
    pool = [int(i) for i in pool if scores[i] > 0]
    selected = []
    while pool and len(selected) < k:

        def adjusted(i):
            if not selected or mode != "hybrid":
                return scores[i]
            overlap = max(0, float(np.max(vectors[selected] @ vectors[i])) - 0.55)
            return scores[i] - 0.24 * overlap

        best = max(pool, key=adjusted)
        pool.remove(best)
        selected.append(best)
    return [
        dict(
            position=i,
            score=round(float(scores[i]), 4),
            semantic=round(float(dense[i]), 4),
            keyword=round(float(lexical[i]), 4),
        )
        for i in selected
    ]
