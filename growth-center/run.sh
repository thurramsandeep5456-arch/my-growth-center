#!/usr/bin/env sh
# Starts the Growth Center on http://localhost:${PORT:-8000}
cd "$(dirname "$0")" && python3 -m app.server
