"""Scenario S2: latenza aggiunta dal gateway.

Prerequisito: il sistema avviato con la porta di MockServer esposta per la misura di
riferimento:
    docker compose -f docker-compose.yml -f validation/docker-compose.validation.yml up --build

Uso:
    python validation/s2_latency_benchmark.py
    python validation/s2_latency_benchmark.py --requests 600 --concurrency 30 --repeat 3

Per ogni ripetizione si misura la stessa serie di richieste di circa 1 KB con
30 richieste contemporanee:
- riferimento: applicazione -> mock-LLM, direttamente;
- gateway: applicazione -> DoganaRail -> mock-LLM.
Obiettivo: latenza aggiunta al 95° percentile <= 100 ms.

Ogni richiesta al gateway usa una chiave API diversa, quindi un client diverso.
"""

import argparse
import asyncio
import time
import uuid

import httpx
from common import percentile, save_results

TARGET_ADDED_P95_MS = 100.0
OVERHEAD_HEADER = "X-DoganaRail-Overhead-Ms"
MAX_REFERENCE_P50_MS = 50.0
CHAT_PATH = "/v1/chat/completions"

# Messaggio lecito di circa 1 KB
SENTENCE = (
    "Vorrei organizzare una gita di un giorno in Puglia con alcuni amici, "
    "visitando un borgo sul mare e assaggiando i piatti tipici della zona. "
)
PAYLOAD_TEXT = (SENTENCE * 8)[:1000]


async def measure(
    base_url: str, total: int, concurrency: int, use_gateway: bool
) -> tuple[list[float], list[float], int]:
    """Invia `total` richieste con `concurrency` richieste contemporanee.
    Restituisce le latenze in ms delle risposte riuscite, la latenza aggiunta dichiarata
    dal gateway e il numero di errori."""

    semaphore = asyncio.Semaphore(concurrency)
    latencies: list[float] = []
    overheads: list[float] = []
    errors = 0
    limits = httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency)
    body = {"messages": [{"role": "user", "content": PAYLOAD_TEXT}]}

    async with httpx.AsyncClient(base_url=base_url, timeout=30, limits=limits) as client:

        async def one() -> None:
            nonlocal errors
            headers = {"Authorization": f"Bearer bench-{uuid.uuid4().hex}"} if use_gateway else {}
            async with semaphore:
                start = time.perf_counter()
                try:
                    response = await client.post(CHAT_PATH, json=body, headers=headers)
                    response.raise_for_status()
                    elapsed = (time.perf_counter() - start) * 1000
                    if use_gateway:
                        if response.json()["doganarail"]["action"] != "allow":
                            errors += 1
                            return
                        overheads.append(float(response.headers[OVERHEAD_HEADER]))
                except (httpx.HTTPError, KeyError, ValueError):
                    errors += 1
                    return
                latencies.append(elapsed)

        await asyncio.gather(*(one() for _ in range(total)))
    return latencies, overheads, errors


def stats(latencies: list[float]) -> dict:
    return {
        "n": len(latencies),
        "media": sum(latencies) / len(latencies),
        "p50": percentile(latencies, 50),
        "p95": percentile(latencies, 95),
        "p99": percentile(latencies, 99),
    }


async def run(args: argparse.Namespace) -> dict:
    print(f"Riscaldamento ({args.warmup} richieste per lato)...")
    await measure(args.model, args.warmup, args.concurrency, use_gateway=False)
    _, check, _ = await measure(args.gateway, args.warmup, args.concurrency, use_gateway=True)
    if not check:
        raise SystemExit(
            f"Il gateway non restituisce l'intestazione {OVERHEAD_HEADER}: "
            "aggiornate il codice e ricostruite l'immagine (docker compose up --build)."
        )

    runs = []
    for i in range(1, args.repeat + 1):
        base, _, base_err = await measure(args.model, args.requests, args.concurrency, False)
        gate, over, gate_err = await measure(args.gateway, args.requests, args.concurrency, True)
        b, g, o = stats(base), stats(gate), stats(over)
        added = {k: g[k] - b[k] for k in ("media", "p50", "p95", "p99")}
        runs.append(
            {
                "ripetizione": i,
                "latenza_aggiunta": o,
                "riferimento": b,
                "gateway": g,
                "differenza": added,
                "errori_riferimento": base_err,
                "errori_gateway": gate_err,
            }
        )
        print(
            f"Ripetizione {i}: latenza aggiunta p95 {o['p95']:.1f} ms "
            f"(confronto: riferimento {b['p95']:.1f} ms, gateway {g['p95']:.1f} ms; "
            f"errori {base_err}/{gate_err})"
        )
    return {
        "parametri": {
            "richieste": args.requests,
            "concorrenza": args.concurrency,
            "riscaldamento": args.warmup,
            "dimensione_messaggio": len(PAYLOAD_TEXT.encode()),
        },
        "ripetizioni": runs,
        "p95_aggiunto_peggiore": max(r["latenza_aggiunta"]["p95"] for r in runs),
        "riferimento_lento": any(r["riferimento"]["p50"] > MAX_REFERENCE_P50_MS for r in runs),
    }


def markdown_report(data: dict) -> str:
    p = data["parametri"]
    lines = [
        "# Scenario S2 – latenza aggiunta dal gateway",
        "",
        f"{p['richieste']} richieste per lato e ripetizione, {p['concorrenza']} contemporanee, "
        f"messaggio di {p['dimensione_messaggio']} byte, {p['riscaldamento']} di riscaldamento.",
        "",
        "## Latenza aggiunta dal gateway (misura principale)",
        "",
        "| Ripetizione | p50 | p95 | p99 | Errori |",
        "|---|---|---|---|---|",
    ]
    for r in data["ripetizioni"]:
        o = r["latenza_aggiunta"]
        lines.append(
            f"| {r['ripetizione']} | {o['p50']:.1f} | **{o['p95']:.1f}** | {o['p99']:.1f} "
            f"| {r['errori_riferimento']}/{r['errori_gateway']} |"
        )
    lines += [
        "",
        "## Confronto con il modello chiamato direttamente",
        "",
        "| Ripetizione | p50 rif. | p50 gateway | p95 rif. | p95 gateway | differenza p95 |",
        "|---|---|---|---|---|---|",
    ]
    for r in data["ripetizioni"]:
        b, g, d = r["riferimento"], r["gateway"], r["differenza"]
        lines.append(
            f"| {r['ripetizione']} | {b['p50']:.1f} | {g['p50']:.1f} | {b['p95']:.1f} "
            f"| {g['p95']:.1f} | {d['p95']:.1f} |"
        )
    worst = data["p95_aggiunto_peggiore"]
    verdict = "raggiunto" if worst <= TARGET_ADDED_P95_MS else "NON raggiunto"
    lines += [
        "",
        f"Valori in millisecondi. Peggior p95 della latenza aggiunta: {worst:.1f} ms "
        f"(obiettivo <= {TARGET_ADDED_P95_MS:.0f} ms: {verdict}).",
    ]
    if data["riferimento_lento"]:
        lines += [
            "",
            f"Nota: il modello simulato da solo ha una mediana sopra {MAX_REFERENCE_P50_MS:.0f} "
            "ms, quindi la tabella di confronto è dominata dal suo rumore. La misura "
            "principale non ne dipende.",
        ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gateway", default="http://localhost:8000")
    parser.add_argument("--model", default="http://localhost:1080")
    parser.add_argument("--requests", type=int, default=600)
    parser.add_argument("--concurrency", type=int, default=30)
    parser.add_argument("--warmup", type=int, default=60)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()

    data = asyncio.run(run(args))
    report = markdown_report(data)
    json_path, md_path = save_results("s2_latency", data, report)
    print()
    print(report)
    print(f"Risultati: {json_path} e {md_path}")


if __name__ == "__main__":
    main()
