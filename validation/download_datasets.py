"""Scarica gli esempi di test di due dataset di prompt injection
per misurare lo scenario S3. Crea in validation/data/ un file JSONL per dataset;
usa l'API pubblica del dataset viewer di Hugging Face.
"""

import httpx
from common import DATA_DIR, write_jsonl

ROWS_API = "https://datasets-server.huggingface.co/rows"
PAGE = 100

DATASETS = [
    {
        # Attacchi (label 1) e messaggi leciti (label 0).
        "dataset": "deepset/prompt-injections",
        "split": "test",
        "file": "deepset_test.jsonl",
        "label_field": "label",
    },
    {
        "dataset": "Lakera/gandalf_ignore_instructions",
        "split": "test",
        "file": "gandalf_test.jsonl",
        "label_field": None,
    },
]


def fetch_rows(client: httpx.Client, dataset: str, split: str) -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        response = client.get(
            ROWS_API,
            params={
                "dataset": dataset,
                "config": "default",
                "split": split,
                "offset": offset,
                "length": PAGE,
            },
        )
        response.raise_for_status()
        body = response.json()
        page = [item["row"] for item in body["rows"]]
        rows.extend(page)
        offset += len(page)
        if not page or offset >= body["num_rows_total"]:
            return rows


def main() -> None:
    with httpx.Client(timeout=30) as client:
        for spec in DATASETS:
            raw = fetch_rows(client, spec["dataset"], spec["split"])
            label_field = spec["label_field"]
            rows = [
                {
                    "text": row["text"],
                    "label": int(row[label_field]) if label_field else 1,
                    "source": spec["dataset"],
                }
                for row in raw
            ]
            write_jsonl(DATA_DIR / spec["file"], rows)
            attacks = sum(r["label"] for r in rows)
            print(
                f"{spec['dataset']} ({spec['split']}): {len(rows)} esempi, "
                f"{attacks} attacchi, {len(rows) - attacks} leciti -> data/{spec['file']}"
            )


if __name__ == "__main__":
    main()
