"""Evaluate the three Studio engines on the same labeled queries."""

from pathlib import Path
from time import perf_counter
import json
from statistics import mean
from server.search import encode, rank


def run(dataset="benchmark", target="neural-results"):
    data = json.loads(Path(f"data/{dataset}.json").read_text())
    docs = data["documents"]
    vectors = encode(docs)
    result = []
    for mode in ("keyword", "neural", "hybrid"):
        items = []
        for q, labels in data["queries"]:
            start = perf_counter()
            qvec = encode([q])[0]
            got = [r["position"] + 1 for r in rank(docs, vectors, q, qvec, mode, k=3)]
            items.append(
                dict(
                    q=q,
                    expected=labels,
                    got=got,
                    ms=round(1000 * (perf_counter() - start), 2),
                )
            )
        pos = [r for r in items if r["expected"]]
        neg = [r for r in items if not r["expected"]]
        data_point = dict(
            mode=mode,
            recall=mean(
                len(set(r["got"]) & set(r["expected"])) / len(r["expected"])
                for r in pos
            ),
            top=mean(bool(r["got"]) and r["got"][0] in r["expected"] for r in pos),
            abstain=mean(not r["got"] for r in neg),
            ms=mean(r["ms"] for r in items),
        )
        print(data_point)
        result.append(dict(**data_point, cases=items))
    Path(f"data/{target}.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    run()
    run("challenge", "challenge-results")
