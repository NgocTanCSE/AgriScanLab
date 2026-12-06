#!/usr/bin/env bash
# Smoke test for the Docker lab stack. Usage:
#   ./scripts/lab-smoke.sh
#   BASE=http://localhost:8887 ./scripts/lab-smoke.sh
set -euo pipefail

BASE="${BASE:-http://localhost:8887}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

pass() { printf '  [PASS] %s\n' "$1"; }
fail() { printf '  [FAIL] %s\n' "$1"; exit 1; }

echo "AgriScan Lab smoke test — $BASE"

health="$(curl -fsS "$BASE/lab/health")"
python3 - "$health" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
assert d.get("status") == "ok", d
assert d.get("db") is True, d
print("  [PASS] /lab/health status=ok, captures=%s, models=%s" % (d.get("captures"), len(d.get("models", []))))
PY

models="$(curl -fsS "$BASE/lab/models")"
python3 - "$models" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
assert d.get("models"), d
print("  [PASS] /lab/models -> %s" % ", ".join(m["name"] for m in d["models"]))
PY

img="$(find .research_data -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' \) 2>/dev/null | head -1 || true)"
if [ -z "$img" ]; then
  img="$(find db/api/uploads -maxdepth 1 -type f \( -iname '*.jpg' -o -iname '*.png' \) | head -1)"
fi
[ -n "$img" ] || fail "no test image found"

python3 - "$img" > /tmp/lab-smoke.json <<'PY'
import base64, json, sys
b = open(sys.argv[1], 'rb').read()
print(json.dumps({
    'image': 'data:image/jpeg;base64,' + base64.b64encode(b).decode(),
    'crop': 'rice',
    'model': 'hsv_svm_rice',
    'orchard_id': 'SMOKE',
    'plant_id': 'P-SMOKE',
    'leaf_id': 'L-SMOKE',
    'label': 'blast',
    'severity': 'warning',
    'annotator': 'smoke',
    'label_source': 'expert',
}))
PY

pred="$(curl -fsS -X POST "$BASE/lab/predict" -H 'Content-Type: application/json' --data-binary @/tmp/lab-smoke.json)"
python3 - "$pred" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
assert d.get("ok") and d.get("prediction", {}).get("disease"), d
p = d["prediction"]
print("  [PASS] /lab/predict -> %s (%.1f%%, %s ms)" % (
    p.get("disease_label"), float(p.get("confidence", 0)), p.get("latency_ms")))
PY

cap="$(curl -fsS -X POST "$BASE/lab/captures" -H 'Content-Type: application/json' --data-binary @/tmp/lab-smoke.json)"
cid="$(python3 - "$cap" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
print(d["capture"]["id"])
PY
)"
echo "  [PASS] /lab/captures -> $cid"
curl -fsS -X DELETE "$BASE/lab/captures/$cid" >/dev/null
echo "  [PASS] DELETE /lab/captures/$cid"
echo "All lab smoke tests passed."
