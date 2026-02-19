#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Activate virtual environment if it exists
if [ -f "venv/bin/activate" ]; then
  source venv/bin/activate
fi

# Install requirements.txt
pip install -r requirements.txt

echo "Starting HTTP server on port 8080..."
python3 -m http.server 8080 &
HTTP_PID=$!

echo "Starting agent..."
python3 agent.py >> log_axol 2>&1 &
AGENT_PID=$!

echo "Agent PID: $AGENT_PID"
echo "HTTP PID:  $HTTP_PID"
echo "Logs:      http://$(hostname -I | awk '{print $1}'):8080"
echo ""
echo "Press Ctrl+C to stop both."

# On Ctrl+C, kill both
trap "echo ''; echo 'Stopping...'; kill $AGENT_PID $HTTP_PID 2>/dev/null; exit 0" SIGINT SIGTERM

wait
