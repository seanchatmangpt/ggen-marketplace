#!/usr/bin/env python3
"""Build a repo-wide pack-staleness census: age-by-last-git-touch, cross-
referenced against `marketplace.active.toml`'s canonical active list and
`lifecycle.toml`'s already-tracked packs.

Investigation/classification ONLY. Does not delete, move, retire, or modify
any pack directory, `marketplace.active.toml`, or `lifecycle.toml`. Age is a
weak signal on its own in a fast-churning catalog (confirmed 2026-11-24: the
oldest pack on disk was last touched only ~45 days ago, since a one-time
"7d-staleness deletion court" on 2026-10-01 already purged 68 packs) -- this
census exists to turn that weak signal into a bounded, reusable review queue,
never into an automatic deletion/consolidation trigger.

Age is computed in one pass (`git log --name-only --format='COMMIT|%cI'`),
not one `git log` call per pack directory -- 382 packs x per-directory calls
would be slow and is unnecessary when one pass over the whole log, bucketed
by the `packs/<name>/` path prefix, gives the same real last-touch date.

Usage:
    python3 scripts/staleness_census.py --report /tmp/staleness.json
    python3 scripts/staleness_census.py --cutoff-days 30 --as-of 2026-11-24
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "packs"
ACTIVE_TOML = ROOT / "marketplace.active.toml"
LIFECYCLE_TOML = ROOT / "lifecycle.toml"


def refusal(code: str, detail: str) -> str:
    return f"REFUSED:{code}:{detail}"


def real_pack_names() -> list[str]:
    """Real pack directory names under packs/ -- dot-dirs excluded (runtime
    cache, not packs; same exclusion marketplace.py's inspect_marketplace()
    applies)."""
    if not PACKS.is_dir():
        raise SystemExit(refusal("PACKS_DIRECTORY_MISSING", "packs"))
    return sorted(
        path.name
        for path in PACKS.iterdir()
        if path.is_dir() and not path.name.startswith(".")
    )


def last_touch_dates() -> dict[str, str]:
    """{pack_name: last-commit-ISO8601-date} for every pack directory that
    has at least one commit touching it, via one real `git log` pass over
    the whole repo (not a per-directory call)."""
    try:
        raw = subprocess.run(
            ["git", "log", "--name-only", "--format=COMMIT|%cI"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(refusal("GIT_LOG_FAILED", str(exc))) from exc

    last_touch: dict[str, str] = {}
    current_date: str | None = None
    for line in raw.splitlines():
        if line.startswith("COMMIT|"):
            current_date = line.split("|", 1)[1]
            continue
        if not line or current_date is None:
            continue
        if line.startswith("packs/"):
            parts = line.split("/", 2)
            if len(parts) >= 2:
                pack_name = parts[1]
                # git log is newest-first; first date seen per pack is the
                # most recent real touch -- never overwrite it.
                last_touch.setdefault(pack_name, current_date)
    return last_touch


def active_pack_names() -> set[str]:
    if not ACTIVE_TOML.is_file():
        return set()
    try:
        document = tomllib.loads(ACTIVE_TOML.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise SystemExit(refusal("ACTIVE_TOML_INVALID", str(exc))) from exc
    active = document.get("active", {})
    names = active.get("packs", []) if isinstance(active, dict) else []
    return {n for n in names if isinstance(n, str)}


def lifecycle_entries() -> dict[str, dict]:
    if not LIFECYCLE_TOML.is_file():
        return {}
    try:
        document = tomllib.loads(LIFECYCLE_TOML.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise SystemExit(refusal("LIFECYCLE_TOML_INVALID", str(exc))) from exc
    packs = document.get("packs", {})
    return packs if isinstance(packs, dict) else {}


def build_census(cutoff_days: int, as_of: _dt.date) -> dict:
    names = real_pack_names()
    touches = last_touch_dates()
    active = active_pack_names()
    lifecycle = lifecycle_entries()
    cutoff = as_of - _dt.timedelta(days=cutoff_days)

    records = []
    for name in names:
        touch_iso = touches.get(name)
        age_days: int | None = None
        stale: bool | None = None
        if touch_iso is not None:
            touch_date = _dt.datetime.fromisoformat(touch_iso).date()
            age_days = (as_of - touch_date).days
            stale = touch_date < cutoff
        entry = lifecycle.get(name)
        records.append(
            {
                "name": name,
                "last_touch": touch_iso,
                "age_days": age_days,
                "stale": stale,
                "active": name in active,
                "lifecycle_tracked": entry is not None,
                "lifecycle_state": entry.get("state") if isinstance(entry, dict) else None,
                "lifecycle_intent": entry.get("intent") if isinstance(entry, dict) else None,
            }
        )

    records.sort(key=lambda r: (r["age_days"] is None, -(r["age_days"] or 0), r["name"]))

    stale_records = [r for r in records if r["stale"]]
    review_backlog = [
        r["name"]
        for r in stale_records
        if not r["active"] and not r["lifecycle_tracked"]
    ]

    return {
        "schema": "ggen-marketplace.staleness-census.v1",
        "as_of": as_of.isoformat(),
        "cutoff_days": cutoff_days,
        "cutoff_date": cutoff.isoformat(),
        "total_packs": len(records),
        "stale_count": len(stale_records),
        "fresh_count": len(records) - len(stale_records),
        "stale_active_count": sum(1 for r in stale_records if r["active"]),
        "stale_lifecycle_tracked_count": sum(
            1 for r in stale_records if r["lifecycle_tracked"]
        ),
        "review_backlog_count": len(review_backlog),
        "review_backlog": review_backlog,
        "packs": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=None, help="Path to write the JSON census report.")
    parser.add_argument("--cutoff-days", type=int, default=30, help="Staleness threshold in days (default 30).")
    parser.add_argument(
        "--as-of",
        type=str,
        default=None,
        help="ISO date to compute age against (default: today, UTC).",
    )
    args = parser.parse_args()

    as_of = (
        _dt.date.fromisoformat(args.as_of)
        if args.as_of
        else _dt.datetime.now(_dt.timezone.utc).date()
    )

    census = build_census(args.cutoff_days, as_of)
    payload = json.dumps(census, indent=2, sort_keys=False)
    if args.report is not None:
        args.report.write_text(payload + "\n", encoding="utf-8")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
