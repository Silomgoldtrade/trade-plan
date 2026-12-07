#!/usr/bin/env python3
"""Delete plans in uploads/ older than KEEP_DAYS (default 3).

Age = time since the file was last committed (uploaded). The newest file of
each pair is always kept, so the fixed links never go empty (e.g. over a
weekend with no new plan). Prints each deleted file; deletes only, no commit.
"""
from __future__ import annotations

import os
import sys
import time

from build import PAIRS, UPLOADS, file_time, pair_of

KEEP_DAYS = float(os.environ.get("KEEP_DAYS", "3"))


def main() -> int:
    cutoff = time.time() - KEEP_DAYS * 86400
    files = [p for p in UPLOADS.rglob("*") if p.is_file() and p.suffix.lower() in (".html", ".htm")]
    dated = sorted(((file_time(p), p.name, p) for p in files), reverse=True)

    keep = set()
    for key in PAIRS:
        newest = next((p for _, _, p in dated if pair_of(p.name) == key), None)
        if newest:
            keep.add(newest)

    removed = 0
    for ts, _, p in dated:
        if ts < cutoff and p not in keep:
            p.unlink()
            print(f"Removed {p.relative_to(UPLOADS.parent)} (uploaded {time.strftime('%Y-%m-%d %H:%M', time.gmtime(ts))} UTC)")
            removed += 1
    print(f"Cleanup: removed {removed}, kept {len(files) - removed} (older than {KEEP_DAYS:g} days are removed; newest per pair always kept)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
