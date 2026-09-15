#!/usr/bin/env bash
set -euo pipefail

BOSCH_DIR="$HOME/bosch-api"

CERT="$BOSCH_DIR/oss_boschshcpy_client_64-da-a0-41-89-d0_cert.pem"
KEY="$BOSCH_DIR/oss_boschshcpy_client_64-da-a0-41-89-d0_key.pem"

URL="https://192.168.4.25:8444/remote/json-rpc"

#LOG_DIR="$HOME/scripts/02_baseline_event_aufnahmen"
#LOG="$LOG_DIR/longpoll_events_baseline.jsonl"

LOG="${1:-$HOME/scripts/02_baseline_event_aufnahmen/longpoll_events_baseline.jsonl}"


mkdir -p "$(dirname "$LOG")"
touch "$LOG"

cd "$BOSCH_DIR"

echo "Creating Bosch Long Poll subscription..."

POLL_ID=$(
  curl -sk \
    --cert "$CERT" \
    --key "$KEY" \
    -H "Content-Type: application/json" \
    -H "api-version: 3.12" \
    -d '[{
      "jsonrpc":"2.0",
      "method":"RE/subscribe",
      "params":["com/bosch/sh/remote/*",null]
    }]' \
    "$URL" |
  python3 -c '
import sys, json

data = json.load(sys.stdin)

if not data or "result" not in data[0]:
    raise SystemExit("Subscription failed: " + json.dumps(data))

print(data[0]["result"])
'
)

echo "Subscription ID: $POLL_ID"
echo "Log: $LOG"
echo "Long Polling started. Stop with Ctrl+C."
echo

while true; do
  RESPONSE=$(
    curl -sk \
      --cert "$CERT" \
      --key "$KEY" \
      -H "Content-Type: application/json" \
      -H "api-version: 3.12" \
      -d "[{
        \"jsonrpc\":\"2.0\",
        \"method\":\"RE/longPoll\",
        \"params\":[\"$POLL_ID\",30]
      }]" \
      "$URL"
  )

  printf '%s' "$RESPONSE" |
  python3 -c '
import sys, json, time

try:
    data = json.load(sys.stdin)

    print(json.dumps({
        "received_epoch": time.time(),
        "response": data
    }, separators=(",", ":")))

except Exception as e:
    print(json.dumps({
        "received_epoch": time.time(),
        "error": str(e)
    }, separators=(",", ":")))
' | tee -a "$LOG"

done
