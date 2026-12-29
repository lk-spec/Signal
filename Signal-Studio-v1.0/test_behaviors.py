"""Checks for retrieval, quality measurement and local file validation."""

import json
from pathlib import Path
import pytest
import numpy as np
from server.search import encode, rank
from server.insights import annotate, summarize
from server.ingest import convert
from server.discovery import discover
from server.generation import generate
from product import draft


@pytest.mark.parametrize(
    "raw,kind",
    [
        ("[]", "json"),
        ("[{}]", "json"),
        ('[{"text":42}]', "json"),
        ("text,day\ntest,2026-02-30", "csv"),
        ("text\n", "csv"),
        ("text\n" + ("x" * 3001), "csv"),
    ],
)
def test_bad_input(raw, kind):
    with pytest.raises((ValueError, KeyError)):
        convert(raw, kind)


def test_evidence_plan():
    output = draft(
        "Improve search relevance", "Planned", [(44, "Exact report", "Test")]
    )
    assert "[44] Test" in output and "successful searches" in output


def test_empty_draft():
    with pytest.raises(ValueError):
        draft("a", "Planned", [])


@pytest.mark.parametrize(
    "text,label",
    [
        ("Checkout failed", "Negative"),
        ("Love the search", "Positive"),
        ("What are invoices?", "Neutral"),
    ],
)
def test_review_label(text, label):
    r = annotate(dict(id=8, body=text, source="a", segment="test", day="2025-01-01"))
    assert r["sentiment"] == label
    assert 0 <= summarize([r])[0]["score"] <= 100


def test_tiny_cluster():
    assert discover([{"body": "same"}] * 10, np.ones((10, 384))) == []


def test_exact_vs_neural():
    docs = [
        "The mobile app crashes when attaching photos",
        "International payment methods",
    ]
    v = encode(docs)
    q = "Problem uploading pictures from a smartphone"
    x = encode([q])[0]
    assert not rank(docs, v, q, x, "keyword")
    assert rank(docs, v, q, x, "neural")[0]["position"] == 0
    assert np.allclose(np.linalg.norm(v, axis=1), 1)


def test_empty():
    assert rank([], np.empty((0, 384)), "test", np.ones(384)) == []


def test_rerank():
    v = np.array([[1.0, 0], [0.99, 0.01], [0.69, 0.72]])
    # Very similar candidates remain discoverable while ranking favors coverage.
    order = rank(["one", "two", "three"], v, "alien", np.array([1.0, 0]), "hybrid")
    assert sorted(r["position"] for r in order) == [0, 1, 2]


@pytest.mark.parametrize(
    "dataset,filename",
    [("benchmark", "neural-results"), ("challenge", "challenge-results")],
)
def test_metrics(dataset, filename):
    fixture = json.loads(Path(f"data/{dataset}.json").read_text())
    for result in json.loads(Path(f"data/{filename}.json").read_text()):
        assert len(result["cases"]) == len(fixture["queries"])
        recalls = []
        for row, (query, ids) in zip(result["cases"], fixture["queries"]):
            assert query == row["q"] and ids == row["expected"]
            assert len(row["got"]) <= 3
            if ids:
                recalls.append(len(set(ids) & set(row["got"])) / len(ids))
        assert np.isclose(np.mean(recalls), result["recall"])
