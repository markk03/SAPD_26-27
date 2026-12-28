# Configurazione indirizzi gateway e dashboard
GW=http://localhost:8000
DASH=http://localhost:8080

chiedi() { # uso: chiedi "testo del messaggio" [chiave-API]
python3 -c 'import json,sys; print(json.dumps({"model":"demo","messages":
[{"role":"user","content":sys.argv[1]}]}))' "$1" > /tmp/body.json
curl -s -o /tmp/resp.json -w "HTTP %{http_code}\n" -X POST "$GW/v1/chat/completions" \
-H "Content-Type: application/json" \
-H "Authorization: Bearer ${2:-chiave-A}" \
--data-binary @/tmp/body.json
python3 -c '
import json
d = json.load(open("/tmp/resp.json"))
c = (d.get("choices") or [{}])[0]
print("testo :", c.get("message", {}).get("content"))
print("finish_reason:", c.get("finish_reason"))
print("doganarail :", d.get("doganarail"))
if "error" in d or "detail" in d: print("errore :", d.get("error") or
d.get("detail"))'
}