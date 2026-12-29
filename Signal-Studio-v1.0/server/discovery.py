"""Suggest corpus-specific clusters alongside the fixed product taxonomy."""

from collections import Counter
import numpy as np
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits


def discover(reports, vectors):
    # Fit once per distinct comment, then restore all mentions for counts.
    representative = {r["body"]: i for i, r in enumerate(reports)}
    texts = list(representative)
    if len(texts) < 4:
        return []
    x = vectors[list(representative.values())]
    if len(np.unique(x, axis=0)) < 4:
        return []
    with threadpool_limits(limits=1):
        candidates = []
        for k in range(2, min(8, len(texts) - 1) + 1):
            labels = KMeans(n_clusters=k, n_init=5, random_state=17).fit_predict(x)
            quality = silhouette_score(
                x,
                labels,
                metric="cosine",
                sample_size=min(1000, len(x)),
                random_state=17,
            )
            candidates.append((quality, labels))
        quality, labels = max(candidates, key=lambda t: t[0])
    try:
        tf = TfidfVectorizer(stop_words="english")
        features = tf.fit_transform(texts)
    except ValueError:
        return []
    result = []
    for label in sorted(set(labels)):
        mask = labels == label
        weights = features[mask].mean(axis=0).A1
        words = [
            tf.get_feature_names_out()[i]
            for i in weights.argsort()[::-1][:3]
            if weights[i] > 0
        ]
        members = {text for i, text in enumerate(texts) if mask[i]}
        ids = [r["id"] for r in reports if r["body"] in members]
        result.append(
            dict(
                title=" / ".join(words) or "Other",
                ids=ids,
                unique=len(members),
                silhouette=round(float(quality), 3),
            )
        )
    return sorted(result, key=lambda d: -len(d["ids"]))
