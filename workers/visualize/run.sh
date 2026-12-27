#!/bin/sh
# SSRAM Visualize worker. Zero committed binaries / node_modules. No /tmp writes.
set -eu

DATA="${SSRAM_DATA_DIR:-$HOME/.ssram}"
TMPDIR="$DATA/tmp/visualize"
TMP="$TMPDIR"
TEMP="$TMPDIR"
export TMPDIR TMP TEMP
mkdir -p "$TMPDIR" "$DATA/tools"

PREFLIGHT=0
TOPIC=""
OUT="$TMPDIR"
MODE="interactive"
ENGINE=""

while [ $# -gt 0 ]; do
  case "$1" in
    --preflight) PREFLIGHT=1; shift ;;
    --topic) TOPIC="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    --mode) MODE="${2:-}"; shift 2 ;;
    --engine) ENGINE="${2:-}"; shift 2 ;;
    --help|-h)
      echo "usage: workers/visualize/run.sh --preflight | --topic TEXT [--out DIR] [--mode interactive|studio|diff] [--engine A|C]"
      exit 0
      ;;
    *) shift ;;
  esac
done

node_major() {
  if ! command -v node >/dev/null 2>&1; then
    echo 0
    return
  fi
  node -v 2>/dev/null | sed 's/^v//' | cut -d. -f1
}

chromium_bin() {
  for c in chromium chromium-browser google-chrome google-chrome-stable chrome; do
    if command -v "$c" >/dev/null 2>&1; then
      command -v "$c"
      return
    fi
  done
  echo ""
}

ram_mib() {
  if [ -r /proc/meminfo ]; then
    awk '/MemAvailable:/ { printf "%d", $2/1024 }' /proc/meminfo
  else
    echo 0
  fi
}

NODE_MAJOR=$(node_major)
CHROME=$(chromium_bin)
RAM=$(ram_mib)
FULL=0
if [ "$NODE_MAJOR" -ge 24 ] && [ -n "$CHROME" ]; then
  FULL=1
fi

json_escape() {
  printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

emit_preflight() {
  MODE_NAME="lite_offline"
  QA=false
  if [ "$FULL" -eq 1 ]; then
    MODE_NAME="full"
    # Chromium is present, but QA is only claimed after an actual Chromium run.
    QA=false
  fi
  cat <<EOF
{
  "ok": true,
  "worker": "visualize",
  "mode": "$MODE_NAME",
  "node_major": $NODE_MAJOR,
  "node_required": 24,
  "chromium": "$(json_escape "$CHROME")",
  "chromium_qa": $QA,
  "ram_available_mib": $RAM,
  "tmpdir": "$(json_escape "$TMPDIR")",
  "tools_dir": "$(json_escape "$DATA/tools/visualize")",
  "honest_lite": $([ "$FULL" -eq 1 ] && echo false || echo true)
}
EOF
}

if [ "$PREFLIGHT" -eq 1 ]; then
  emit_preflight
  exit 0
fi

mkdir -p "$OUT"
if [ "$FULL" -eq 1 ]; then
  TOOL="$DATA/tools/visualize"
  if [ ! -f "$TOOL/package.json" ]; then
    if command -v git >/dev/null 2>&1; then
      git clone --depth 1 https://github.com/Aaryan1524/Visualize.git "$TOOL" >/dev/null 2>&1 || true
    fi
  fi
  if [ -f "$TOOL/package.json" ] && [ ! -d "$TOOL/node_modules" ]; then
    (cd "$TOOL" && npm install --omit=dev) >/dev/null 2>&1 || true
  fi
fi

# Honest lite (or full fallback) standalone HTML. chromium_qa is true only after Chromium actually ran.
SRC="$OUT/source.txt"
if [ -n "$TOPIC" ]; then
  printf '%s\n' "$TOPIC" > "$SRC"
else
  printf '%s\n' "interactive explainer" > "$SRC"
fi
HASH=$(sha256sum "$SRC" | awk '{print $1}')
HTML="$OUT/explainer.html"
ENGINE_USED="${ENGINE:-C}"
if [ "$MODE" = "diff" ]; then
  ENGINE_USED="diff"
fi
cat > "$HTML" <<EOF
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>SSRAM Visualize lite</title>
  <style>
    body { font-family: sans-serif; background:#f6f5f0; color:#1f1f1f; margin:24px; }
    .stage { border:1px solid #c8c2b4; padding:16px; background:#fff; }
    input { width: 240px; }
  </style>
</head>
<body>
  <h1>Interactive diagram</h1>
  <p>mode: $( [ "$FULL" -eq 1 ] && echo full || echo lite_offline ) · engine: $ENGINE_USED · chromium_qa: pending</p>
  <div class="stage">
    <label>what-if <input id="k" type="range" min="0" max="100" value="40"/></label>
    <p id="out"></p>
    <p>Topic: $(json_escape "$TOPIC")</p>
  </div>
  <script>
    const evidence = { version: "EvidenceV2", sha256: "$HASH", source: "source.txt" };
    const k = document.getElementById("k");
    const out = document.getElementById("out");
    function draw() { out.textContent = "control=" + k.value + " hash=" + evidence.sha256.slice(0,12); }
    k.addEventListener("input", draw); draw();
  </script>
</body>
</html>
EOF

MODE_NAME="lite_offline"
QA=false
if [ "$FULL" -eq 1 ]; then
  MODE_NAME="full"
  USERDIR="$TMPDIR/chrome-profile"
  mkdir -p "$USERDIR"
  if "$CHROME" --headless --disable-gpu --no-sandbox --user-data-dir="$USERDIR" --dump-dom "file://$HTML" >/dev/null 2>&1; then
    QA=true
  fi
fi
cat <<EOF
{
  "ok": true,
  "mode": "$MODE_NAME",
  "chromium_qa": $QA,
  "html": "$(json_escape "$HTML")",
  "evidence_sha256": "$HASH",
  "engine": "$ENGINE_USED"
}
EOF
