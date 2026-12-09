"""Creator/deployer reputation store — the live-use half of the F18-F20 finding.

`research/creator_reputation.md` shows that a deployer's PRIOR launch volume is a
leak-free NEGATIVE predictor of graduation: first-time deployers graduate at
1.43% (2.86 sigma above baseline) while wallets with 10+ prior launches produced
0 graduates in 821 tokens (p~0.0008). This module turns that into a small,
persistent store a live detector can consult.

Usage (read-only / research scoring only — never a trade action, AGENTS.md §8):

    from creator_history import CreatorHistory
    hist = CreatorHistory.load("data/creator_history.json")
    if hist.is_empty():
        hist = CreatorHistory.build_from_outcomes("data/launch_outcomes.jsonl")

    # When a NEW launch is seen, ask BEFORE recording it (leak-free):
    prior = hist.prior_count(creator)          # launches already on record
    if hist.is_serial_rug(creator):            # 10+ launches, 0 graduates
        downrank()
    hist.record_launch(creator)                # then update the store
    hist.save("data/creator_history.json")

Stdlib only. READ-ONLY with respect to market data; the only state it writes is
its own JSON store.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# A creator with >= this many prior launches and zero graduates is a serial rug.
# Calibrated from F19: 10+ prior launches -> 0/821 graduates.
SERIAL_RUG_MIN_LAUNCHES = 10


@dataclass
class CreatorHistory:
    """creator -> {launches, graduates}. Persisted as a flat JSON dict."""

    records: dict[str, dict[str, int]] = field(default_factory=dict)

    # ---- construction -----------------------------------------------------
    @classmethod
    def build_from_outcomes(cls, outcomes_path: str | Path) -> "CreatorHistory":
        """Bootstrap the store from a launch_outcomes.jsonl file.

        Each outcome row carries `creator` and `graduated`. We replay them in
        file order; the store ends with each creator's lifetime launch/graduate
        counts. (For a strict leak-free per-token prior count, use
        `prior_counts_from_outcomes` below instead.)
        """
        hist = cls()
        path = Path(outcomes_path)
        if not path.exists():
            return hist
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            creator = rec.get("creator")
            if not creator or creator in ("?", "", "None", "unknown"):
                continue
            entry = hist.records.setdefault(creator, {"launches": 0, "graduates": 0})
            entry["launches"] += 1
            if rec.get("graduated"):
                entry["graduates"] += 1
        return hist

    # ---- persistence ------------------------------------------------------
    @classmethod
    def load(cls, path: str | Path) -> "CreatorHistory":
        path = Path(path)
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return cls()
        records = {c: {"launches": int(v.get("launches", 0)),
                       "graduates": int(v.get("graduates", 0))}
                   for c, v in data.get("records", {}).items()}
        return cls(records=records)

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"records": self.records}
        path.write_text(json.dumps(payload), encoding="utf-8")

    # ---- lookups ----------------------------------------------------------
    def is_empty(self) -> bool:
        return not self.records

    def prior_count(self, creator: str) -> int:
        """Launches already on record for this creator (call BEFORE record_launch)."""
        entry = self.records.get(creator)
        return entry["launches"] if entry else 0

    def graduate_count(self, creator: str) -> int:
        entry = self.records.get(creator)
        return entry["graduates"] if entry else 0

    def reputation(self, creator: str) -> dict:
        entry = self.records.get(creator)
        if not entry:
            return {"launches": 0, "graduates": 0, "grad_rate": 0.0}
        n, g = entry["launches"], entry["graduates"]
        return {"launches": n, "graduates": g,
                "grad_rate": (g / n * 100) if n else 0.0}

    def is_serial_rug(self, creator: str,
                      min_launches: int = SERIAL_RUG_MIN_LAUNCHES) -> bool:
        """True if the creator has >= min_launches prior launches and 0 graduates.

        Per F18/F19 this is the robust, actionable negative signal.
        """
        entry = self.records.get(creator)
        if not entry:
            return False
        return entry["launches"] >= min_launches and entry["graduates"] == 0

    # ---- live updates -----------------------------------------------------
    def record_launch(self, creator: str) -> None:
        if not creator or creator in ("?", "", "None", "unknown"):
            return
        entry = self.records.setdefault(creator, {"launches": 0, "graduates": 0})
        entry["launches"] += 1

    def record_graduation(self, creator: str) -> None:
        if not creator or creator in ("?", "", "None", "unknown"):
            return
        entry = self.records.setdefault(creator, {"launches": 0, "graduates": 0})
        entry["graduates"] += 1


def prior_counts_from_outcomes(outcomes_path: str | Path) -> dict[str, list[int]]:
    """Leak-free research helper: for each outcome, the creator's prior launch
    count at that token's creation. Returns creator -> [prior_count per token,
    in chronological order]. Used to reproduce the F18 dose-response table."""
    from collections import defaultdict
    by_creator: dict[str, list[dict]] = defaultdict(list)
    path = Path(outcomes_path)
    if not path.exists():
        return {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("creator") and rec.get("mint"):
            by_creator[rec["creator"]].append(rec)
    out: dict[str, list[int]] = {}
    for creator, recs in by_creator.items():
        recs.sort(key=lambda r: r.get("created_at") or 0)
        out[creator] = [i for i in range(len(recs))]  # prior count == index
    return out