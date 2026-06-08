#!/usr/bin/env bash
# Serves the frontend on http://127.0.0.1:8000
set -e
cd "$(dirname "$0")"
python3 -m http.server 8000 --bind 127.0.0.1
