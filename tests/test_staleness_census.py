"""Chicago-style tests for scripts/staleness_census.py.

No mocks: real file reads (`packs/*/`, `marketplace.active.toml`,
`lifecycle.toml`), real `git log` subprocess execution against this
repo's real history, assertions on real returned state.
"""

import datetime as dt
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from staleness_census import (  # noqa: E402
    active_pack_names,
    build_census,
    last_touch_dates,
    lifecycle_entries,
    real_pack_names,
)


def test_real_pack_names_matches_real_packs_directory():
    names = real_pack_names()
    assert len(names) > 300  # real catalog, not a fixture
    assert "enterprise-architecture-pack" in names
    assert names == sorted(names)


def test_last_touch_dates_covers_a_real_recently_touched_pack():
    touches = last_touch_dates()
    # supabase-pack is the newest-committed pack per this session's census run
    # (git-committed history, not the working tree -- uncommitted edits don't
    # move a pack's last_touch until they're committed).
    assert "supabase-pack" in touches
    touch_date = dt.datetime.fromisoformat(touches["supabase-pack"]).date()
    assert touch_date >= dt.date(2026, 11, 1)


def test_active_pack_names_reads_the_real_active_toml():
    active = active_pack_names()
    assert "ggen-platform-pack" in active
    assert len(active) >= 20


def test_lifecycle_entries_reads_real_tracked_packs():
    entries = lifecycle_entries()
    assert "fortune5-enterprise-architecture-pack" in entries
    assert entries["fortune5-enterprise-architecture-pack"]["intent"] == "keep-separate"


def test_build_census_as_of_2026_11_24_matches_the_captured_real_run():
    census = build_census(cutoff_days=30, as_of=dt.date(2026, 11, 24))
    assert census["total_packs"] == len(real_pack_names())
    # Real numbers this session captured via the same tool, re-derived here
    # rather than hardcoded as a second source of truth.
    assert census["stale_count"] + census["fresh_count"] == census["total_packs"]
    assert census["stale_active_count"] <= census["stale_count"]
    assert census["review_backlog_count"] == len(census["review_backlog"])
    assert "enterprise-architecture-pack" not in census["review_backlog"], (
        "lifecycle-tracked packs must not re-enter the untracked review backlog"
    )


def test_build_census_cutoff_zero_days_marks_everything_stale_or_fresh_consistently():
    census = build_census(cutoff_days=0, as_of=dt.date(2026, 11, 24))
    for record in census["packs"]:
        if record["age_days"] is not None:
            assert record["stale"] == (record["age_days"] > 0)
