"""Write v0.5 feedback to JSON batches. Reads the original file in read-only mode."""

import json, sqlite3, sys
from pathlib import Path


def export(path, folder):
    conn = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        entries = [
            {"text": t, "source": s}
            for t, s in conn.execute("SELECT text,source FROM feedback ORDER BY id")
        ]
    finally:
        conn.close()
    dest = Path(folder)
    dest.mkdir(exist_ok=False)
    for i in range(0, len(entries), 500):
        (dest / f"batch-{i//500+1}.json").write_text(json.dumps(entries[i : i + 500]))


if __name__ == "__main__":
    export(*sys.argv[1:])
