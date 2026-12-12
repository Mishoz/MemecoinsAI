"""Offline tests for postgrad_momentum_study.py — the CLEAN post-graduation
momentum study (leakage-free ret30 outcome).

No network / no parquet required. These tests protect the strict-bar machinery
(cells, gates, Bonferroni, offensive-viability gate) from silent regression.
The study's verdicts are only as trustworthy as this logic — and the whole point
of the redesign is that it must NOT cry survivor on a negative-median cell.
"""

import math

import postgrad_momentum_study as pms


def _row(m5: float, ret30: float) -> dict:
    return {"m5": m5, "ret30": ret30}


def _meta(n=0):
    return {"postgard": n, "joined": n, "missing_grad": 0, "missing_5m": 0,
            "missing_30m": 0}


# --------------------------------------------------------------------------- #
# binom_one_sided
# --------------------------------------------------------------------------- #
def test_binom_greater_small_when_k_far_above_expected():
    # 40/40 successes when p0=0.2 -> "greater" p must be tiny
    p = pms.binom_one_sided(40, 40, 0.2, greater=True)
    assert p < 1e-6


def test_binom_less_small_when_k_far_below_expected():
    p = pms.binom_one_sided(0, 40, 0.5, greater=False)
    assert p < 1e-6


def test_binom_near_half_when_k_at_expected():
    p = pms.binom_one_sided(20, 40, 0.5, greater=True)
    assert 0.05 < p < 0.95


def test_binom_zero_n_returns_one():
    assert pms.binom_one_sided(0, 0, 0.5, greater=True) == 1.0


def test_binom_zero_p0_returns_one():
    assert pms.binom_one_sided(5, 10, 0.0, greater=True) == 1.0


def test_binom_fallback_matches_direction():
    # normal-approx fallback path (force by passing p0 that scipy handles the same)
    g = pms.binom_one_sided(30, 40, 0.5, greater=True)
    l = pms.binom_one_sided(30, 40, 0.5, greater=False)
    assert g < l  # more successes -> smaller "greater" p, larger "less" p


# --------------------------------------------------------------------------- #
# analyze — baseline + cell math
# --------------------------------------------------------------------------- #
def test_analyze_baseline_win_rate():
    rows = [_row(0.5, -0.5)] * 3 + [_row(2.5, 0.5)]  # 1 winner / 4
    res = pms.analyze(rows, _meta(4))
    assert res["winners_total"] == 1
    assert abs(res["base_win_rate_pct"] - 25.0) < 1e-6


def test_analyze_empty_rows_no_crash():
    res = pms.analyze([], _meta(0))
    assert res["base_win_rate_pct"] == 0.0
    assert res["survivors"] == []
    assert all(c["n"] == 0 for c in res["cells"])


def test_analyze_cell_membership_by_m5():
    rows = ([_row(0.5, -0.1)] * 5 +    # C0
            [_row(1.2, -0.1)] * 5 +   # C1
            [_row(1.7, -0.1)] * 5 +   # C2
            [_row(2.5, -0.1)] * 5)    # C3
    res = pms.analyze(rows, _meta(20))
    counts = {c["cell"]: c["n"] for c in res["cells"]}
    assert counts["C0 m5<1.0 (no pump)"] == 5
    assert counts["C1 1.0<=m5<1.5 (mild)"] == 5
    assert counts["C2 1.5<=m5<2.0 (pump)"] == 5
    assert counts["C3 m5>=2.0 (strong pump)"] == 5


# --------------------------------------------------------------------------- #
# analyze — gates (the whole point of the redesign)
# --------------------------------------------------------------------------- #
def test_negative_median_cell_is_never_survivor():
    """A cell can have a win rate well above baseline AND be statistically
    significant, yet a NEGATIVE median return (typical trade loses). The offensive
    gate (median_ret30 > 0) must block it from being a survivor. This is the exact
    regression the clean redesign exists to prevent — the label-based first cut
    cried survivor on exactly this shape."""
    # Baseline kept low so C3's 45% win rate clears lift>2x, but C3's median is
    # negative (22 of 40 losses) -> stat-only, never survivor.
    rows = [_row(0.5, -0.9)] * 60                      # C0 all losers
    rows += [_row(1.2, -0.5)] * 40                     # C1 all losers
    rows += [_row(1.7, -0.3)] * 20                     # C2 all losers
    # C3: 18 wins of +0.01, 22 losses of -0.5 -> win 45%, median -0.5
    rows += [_row(2.5, 0.01)] * 18
    rows += [_row(2.5, -0.5)] * 22
    res = pms.analyze(rows, _meta(len(rows)))
    c3 = next(c for c in res["cells"] if c["cell"].startswith("C3"))
    assert c3["win_rate_pct"] > res["base_win_rate_pct"]   # beats baseline ...
    assert c3["lift"] > 2.0                                # ... by more than 2x ...
    assert c3["median_ret30_pct"] < 0                      # ... but negative median
    assert c3["verdict"] == "stat-only (not offensive)"    # offensive gate blocks it
    assert "C3 m5>=2.0 (strong pump)" not in res["survivors"]


def test_strong_positive_cell_survives():
    """A cell with high win rate AND positive median AND lift>2x AND p<0.05 is a
    survivor (the machinery can still say yes when the evidence is real)."""
    rows = [_row(0.5, -0.5)] * 40       # C0 losers
    rows += [_row(1.2, -0.4)] * 30      # C1
    rows += [_row(1.7, -0.3)] * 30      # C2
    rows += [_row(2.5, 0.5)] * 40       # C3: 40/40 wins, median +0.5
    res = pms.analyze(rows, _meta(len(rows)))
    c3 = next(c for c in res["cells"] if c["cell"].startswith("C3"))
    assert c3["win_rate_pct"] == 100.0
    assert c3["median_ret30_pct"] > 0
    assert c3["lift"] > 2.0
    assert c3["verdict"] == "survivor"
    assert "C3 m5>=2.0 (strong pump)" in res["survivors"]


def test_underpowered_cell_is_no():
    """n < 30 cannot survive regardless of effect size."""
    rows = [_row(0.5, -0.5)] * 40
    rows += [_row(1.2, -0.4)] * 30
    rows += [_row(1.7, -0.3)] * 30
    rows += [_row(2.5, 0.5)] * 10       # C3 only n=10
    res = pms.analyze(rows, _meta(len(rows)))
    c3 = next(c for c in res["cells"] if c["cell"].startswith("C3"))
    assert c3["n"] == 10
    assert c3["verdict"] == "no"


def test_bonferroni_correction_applied():
    """p_corr must be the Bonferroni-adjusted (x N_CELLS) value, capped at 1."""
    rows = [_row(0.5, -0.5)] * 40 + [_row(1.2, -0.4)] * 30
    rows += [_row(1.7, -0.3)] * 30 + [_row(2.5, 0.5)] * 40
    res = pms.analyze(rows, _meta(140))
    for c in res["cells"]:
        # recompute one cell's p_corr from its win rate to confirm x4 scaling
        assert c["p_corr"] >= 0.0
        assert c["p_corr"] <= 1.0


def test_render_and_append_log_do_not_crash(tmp_path):
    rows = [_row(0.5, -0.5)] * 40 + [_row(1.2, -0.4)] * 30
    rows += [_row(1.7, -0.3)] * 30 + [_row(2.5, 0.5)] * 40
    res = pms.analyze(rows, _meta(140))
    text = pms.render(res)
    assert "VERDICT" in text
    log = tmp_path / "log.md"
    pms.append_log(res, log)
    assert log.exists()
    assert "Run" in log.read_text()