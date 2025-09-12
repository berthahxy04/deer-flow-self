#!/bin/bash

# Start both of DeerFlow's backend and web UI server.
# If the user presses Ctrl+C, kill them both.
# Usage: 
#   ./bootstrap.sh                                    # Production mode
#   ./bootstrap.sh --dev                              # Development mode
#   ./bootstrap.sh --debug                            # Production mode with debug logging
#   ./bootstrap.sh --dev --debug                      # Development mode with debug logging
#   ./bootstrap.sh --hide-checkpoint-warnings         # Production mode with checkpoint warnings hidden
#   ./bootstrap.sh --dev --debug --hide-checkpoint-warnings  # All options combined

# Parse arguments
DEV_MODE=false
DEBUG_MODE=false
HIDE_CHECKPOINT_WARNINGS=false

for arg in "$@"; do
  case $arg in
    --dev|-d|dev|development)
      DEV_MODE=true
      ;;
    --debug)
      DEBUG_MODE=true
      ;;
    --hide-checkpoint-warnings)
      HIDE_CHECKPOINT_WARNINGS=true
      ;;
  esac
done

# Build server command based on mode and options
SERVER_CMD="uv run server.py --host 0.0.0.0"

# Add mode-specific options
if [ "$DEV_MODE" = true ]; then
  SERVER_CMD="$SERVER_CMD --reload"
fi

# Add debug logging if requested
if [ "$DEBUG_MODE" = true ]; then
  SERVER_CMD="$SERVER_CMD --log-level debug"
fi

# Add hide checkpoint warnings if requested
if [ "$HIDE_CHECKPOINT_WARNINGS" = true ]; then
  SERVER_CMD="$SERVER_CMD --hide-checkpoint-warnings"
fi

# Set web command and display startup message
if [ "$DEV_MODE" = true ]; then
  WEB_CMD="cd web && pnpm dev"
  if [ "$DEBUG_MODE" = true ]; then
    echo -e "Starting DeerFlow in [DEVELOPMENT] mode with [DEBUG] logging...\n"
  else
    echo -e "Starting DeerFlow in [DEVELOPMENT] mode...\n"
  fi
else
  WEB_CMD="cd web && pnpm start"
  if [ "$DEBUG_MODE" = true ]; then
    echo -e "Starting DeerFlow in [PRODUCTION] mode with [DEBUG] logging...\n"
  else
    echo -e "Starting DeerFlow in [PRODUCTION] mode...\n"
  fi
fi

# Add checkpoint warnings status to startup message
if [ "$HIDE_CHECKPOINT_WARNINGS" = true ]; then
  echo -e "Checkpoint warnings will be hidden.\n"
fi

# Create logs directory if it doesn't exist
mkdir -p logs

# Generate timestamp for log file
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
LOG_FILE="logs/backend_${TIMESTAMP}.log"

# Start services with logging
echo "Backend logs will be saved to: $LOG_FILE"
if [ "$HIDE_CHECKPOINT_WARNINGS" = true ]; then
  export HIDE_CHECKPOINT_WARNINGS=true
  $SERVER_CMD > "$LOG_FILE" 2>&1 & SERVER_PID=$!
else
  $SERVER_CMD > "$LOG_FILE" 2>&1 & SERVER_PID=$!
fi
eval "$WEB_CMD" & WEB_PID=$!

# Set up signal handling
trap "kill $SERVER_PID $WEB_PID" SIGINT SIGTERM

# Wait for processes
wait
