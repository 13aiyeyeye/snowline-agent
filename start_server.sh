#!/usr/bin/env bash
# macOS / Linux 启动脚本：bash start_server.sh
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  exec python3 serve.py
else
  exec python serve.py
fi
