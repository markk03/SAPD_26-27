# Scenario S5 – dalla decisione al bus degli eventi

Richieste inviate: 8; eventi ricevuti: 13.

- Ritardo massimo: 7.7 ms
- Ritardo al 95° percentile: 7.7 ms
- Obiettivo <= 1 s: raggiunto
- Eventi con ID richiesta, azione e regola (o errore): sì

| Fase | Azione | Regola | Severità | Ritardo (ms) |
|---|---|---|---|---|
| input | allow | None | None | 7.7 |
| output | allow | None | None | 1.0 |
| input | block | PI-001 | high | 0.8 |
| input | flag | SI-001 | medium | 1.5 |
| output | allow | None | None | 0.7 |
| input | allow | None | None | 1.3 |
| output | block | IO-001 | high | 1.0 |
| input | allow | None | None | 2.2 |
| output | redact | SI-001 | medium | 0.7 |
| input | allow | None | None | 0.8 |
| output | block | IO-009 | high | 0.9 |
| input | block | PI-010 | high | 1.2 |
| input | block | PI-006 | high | 0.7 |
