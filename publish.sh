#!/usr/bin/env bash
# Usage: ./publish.sh path/to/XAUUSD_plan.html [more files...]
set -euo pipefail
cd "$(dirname "$0")"
[ $# -ge 1 ] || { echo "Usage: ./publish.sh file.html [file2.html ...]"; exit 1; }
git pull --quiet
for f in "$@"; do cp "$f" uploads/ && echo "Added $(basename "$f")"; done
git add uploads
git commit -m "Plan update $(date '+%Y-%m-%d %H:%M')"
git push
echo "Done. The links update in about 1-2 minutes."
