#!/usr/bin/env bash
# Smoke test for the Rust Plan B stack.
#   ./scripts/rust-smoke.sh
#   BASE=http://localhost:8890 ./scripts/rust-smoke.sh
set -euo pipefail

BASE="${BASE:-http://localhost:8890}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "AgriScan Rust Lab smoke test — $BASE"

health="$(curl -fsS "$BASE/api/lab/health")"
python3 - "$health" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
assert d.get("status") == "ok", d
assert d.get("db") is True, d
assert len(d.get("models", [])) >= 2, d
print("  [PASS] /api/lab/health status=ok, captures=%s, models=%s" % (
    d.get("captures"), ", ".join(m["name"] for m in d["models"])))
PY

models="$(curl -fsS "$BASE/api/lab/models")"
python3 - "$models" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
names = [m["name"] for m in d.get("models", [])]
assert "hsv_logreg_rice" in names and "hog_logreg_rice" in names, names
print("  [PASS] /api/lab/models -> " + ", ".join(names))
PY

img="$(find .research_data -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' \) 2>/dev/null | head -1 || true)"
if [ -z "$img" ]; then
  img="$(find db/api/uploads -maxdepth 1 -type f \( -iname '*.jpg' -o -iname '*.png' \) | head -1)"
fi
[ -n "$img" ] || { echo "  [FAIL] no test image"; exit 1; }

for model in hsv_logreg_rice hog_logreg_rice; do
  python3 - "$img" "$model" > /tmp/rust-smoke.json <<'PY'
import base64, json, sys
b = open(sys.argv[1], 'rb').read()
print(json.dumps({
    'image': 'data:image/jpeg;base64,' + base64.b64encode(b).decode(),
    'crop': 'rice',
    'model': sys.argv[2],
    'orchard_id': 'SMOKE',
    'plant_id': 'P-SMOKE',
    'leaf_id': 'L-SMOKE',
    'label': 'blast',
    'severity': 'warning',
    'annotator': 'smoke',
    'label_source': 'expert',
}))
PY
  pred="$(curl -fsS -X POST "$BASE/api/lab/predict" -H 'Content-Type: application/json' --data-binary @/tmp/rust-smoke.json)"
  python3 - "$pred" "$model" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
p = d.get("prediction", {})
assert d.get("ok") and p.get("disease"), d
assert p.get("model_name") == sys.argv[2], p
print("  [PASS] /api/lab/predict %s -> %s (%.1f%%, %s ms)" % (
    sys.argv[2], p.get("disease_label"), float(p.get("confidence", 0)), p.get("latency_ms")))
PY
done

cap="$(curl -fsS -X POST "$BASE/api/lab/captures" -H 'Content-Type: application/json' --data-binary @/tmp/rust-smoke.json)"
cid="$(python3 - "$cap" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
print(d["capture"]["id"])
PY
)"
echo "  [PASS] /api/lab/captures -> $cid"

list="$(curl -fsS "$BASE/api/lab/captures?limit=5")"
python3 - "$list" "$cid" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
ids = [c["id"] for c in d.get("captures", [])]
assert sys.argv[2] in ids, ids
print("  [PASS] /api/lab/captures list contains " + sys.argv[2])
PY

csv_headers="$(curl -fsS -D - "$BASE/api/lab/export.csv" -o /tmp/rust-smoke.csv | tr -d '\r' | grep -i '^content-type:')"
[ -n "$csv_headers" ] || { echo "  [FAIL] CSV content-type"; exit 1; }
grep -q 'id,orchard_id,plant_id,leaf_id,label,severity' /tmp/rust-smoke.csv
echo "  [PASS] /api/lab/export.csv"

ui_code="$(curl -s -o /dev/null -w '%{http_code}' "$BASE/lab/")"
[ "$ui_code" = "200" ] || { echo "  [FAIL] /lab/ -> $ui_code"; exit 1; }
echo "  [PASS] /lab/ -> 200"

curl -fsS -X DELETE "$BASE/api/lab/captures/$cid" >/dev/null
echo "  [PASS] DELETE /api/lab/captures/$cid"
echo "All Rust lab smoke tests passed."
