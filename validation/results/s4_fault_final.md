# Scenario S4 – guasto di un detector (regola in ReDoS)

- Richiesta rifiutata in input: sì
- Tempo di risposta del gateway: 85 ms
- Gateway ancora in funzione (/health): sì
- Richiesta lecita successiva: allow
- Errore nell'evento: prompt_injection: timeout
- Ritardo dell'evento: 5.0 ms (obiettivo <= 1 s: raggiunto)
