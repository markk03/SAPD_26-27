"""Funzioni comuni agli script di validazione: percentili, file JSONL e risultati."""

import json
import math
from datetime import UTC, datetime
from pathlib import Path

VALIDATION_DIR = Path(__file__).resolve().parent
DATA_DIR = VALIDATION_DIR / "data"
RESULTS_DIR = VALIDATION_DIR / "results"


def percentile(values: list[float], p: float) -> float:
    """Percentile p (0-100) con il metodo "nearest rank"."""
    if not values:
        raise ValueError("nessun valore")
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[rank - 1]


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def save_results(name: str, data: dict, report_markdown: str) -> tuple[Path, Path]:
    """Salva i risultati in results/<name>.json e results/<name>.md."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    data = {"run_at": datetime.now(UTC).isoformat(timespec="seconds"), **data}
    json_path = RESULTS_DIR / f"{name}.json"
    md_path = RESULTS_DIR / f"{name}.md"
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(report_markdown, encoding="utf-8")
    return json_path, md_path
