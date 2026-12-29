# Scenario S2 – latenza aggiunta dal gateway

600 richieste per lato e ripetizione, 30 contemporanee, messaggio di 1000 byte, 60 di riscaldamento.

## Latenza aggiunta dal gateway (misura principale)

| Ripetizione | p50 | p95 | p99 | Errori |
|---|---|---|---|---|
| 1 | 21.4 | **87.1** | 153.0 | 0/3 |
| 2 | 20.4 | **66.2** | 127.3 | 0/1 |
| 3 | 20.4 | **64.4** | 134.8 | 0/1 |

## Confronto con il modello chiamato direttamente

| Ripetizione | p50 rif. | p50 gateway | p95 rif. | p95 gateway | differenza p95 |
|---|---|---|---|---|---|
| 1 | 252.4 | 327.7 | 692.1 | 443.3 | -248.8 |
| 2 | 237.4 | 337.2 | 478.1 | 459.7 | -18.4 |
| 3 | 236.8 | 331.3 | 480.9 | 457.7 | -23.2 |

Valori in millisecondi. Peggior p95 della latenza aggiunta: 87.1 ms (obiettivo <= 100 ms: raggiunto).

Nota: il modello simulato da solo ha una mediana sopra 50 ms, quindi la tabella di confronto è dominata dal suo rumore. La misura principale non ne dipende.
