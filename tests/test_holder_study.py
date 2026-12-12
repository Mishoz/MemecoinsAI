"""Offline tests for holder_study.py — the R4 pre-registered study logic.

No network required. These tests protect the strict-bar machinery (cells,
gates, Bonferroni correction, loaders, stratified descriptives) from silent
regression: the study's claims are only as trustworthy as this logic.
"""

import json

import holder_study as hs


def _snap(mint: str, ts: float, phase: str = "initial", dev_share: float = 0.0,
          supply: int = 1_000_000) -> dict:
    return {"ts": ts, "phase": phase, "mint": mint, "dev_share": dev_share,
            "supply": supply, "dev_amount": dev_share * supply}


def _write_jsonl(path, rows) -> None:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


# --------------------------------------------------------------------------- #
# loaders
# --------------------------------------------------------------------------- #
def test_load_initial_snapshots_earliest_wins(tmp_path):
    p = tmp_path / "s.jsonl"
    _write_jsonl(p, [_snap("m1", 100.0, dev_share=0.02),
                     _snap("m1", 50.0, dev_share=0.05),          # earliest wins
                     _snap("m1", 150.0, phase="reanalysis", dev_share=0.9)])
    init = hs.load_initial_snapshots(p)
    assert len(init) == 1
    assert init["m1"]["ts"] == 50.0
    assert init["m1"]["dev_share"] == 0.05


def test_load_initial_snapshots_skips_malformed(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text('{"ts": 1, "phase": "initial", "mint": "ok"}\n'
                 "not json\n"
                 '{"no_mint": true}\n'
                 '{"ts": "bad", "phase": "initial", "mint": "x"}\n')
    init = hs.load_initial_snapshots(p)
    assert list(init) == ["ok"]


def test_load_initial_snapshots_missing_file(tmp_path):
    assert hs.load_initial_snapshots(tmp_path / "nope.jsonl") == {}


def test_load_outcomes_map(tmp_path):
    p = tmp_path / "o.jsonl"
    _write_jsonl(p, [{"mint": "a", "graduated": True},
                     {"mint": "b", "graduated": False},
                     {"nomint": 1}])
    # last-write-wins is defensive; file is unique-per-mint in practice
    out = hs.load_outcomes(p)
    assert out == {"a": True, "b": False}


def test_load_sol_raised(tmp_path):
    p = tmp_path / "o.jsonl"
    _write_jsonl(p, [{"mint": "a", "max_sol_raised": 62.5},
                     {"mint": "b"},                              # missing -> skipped
                     {"mint": "c", "max_sol_raised": "70"}])    # wrong type -> skipped
    assert hs.load_sol_raised(p) == {"a": 62.5}


# --------------------------------------------------------------------------- #
# binomial
# --------------------------------------------------------------------------- #
def test_binom_greatly_significant():
    assert hs.binom_one_sided(10, 100, 0.01, greater=True) < 1e-6


def test_binom_zero_grads_low_stratum():
    # (1-0.01)^50 ~= 0.605
    p = hs.binom_one_sided(0, 50, 0.01, greater=False)
    assert 0.60 < p < 0.61


def test_binom_degenerate_inputs():
    assert hs.binom_one_sided(0, 0, 0.01, greater=True) == 1.0
    assert hs.binom_one_sided(0, 10, 0.0, greater=False) == 1.0


# --------------------------------------------------------------------------- #
# analyze: cells, gates, verdicts
# --------------------------------------------------------------------------- #
def _synthetic(n_c3_grads: int = 10, n_c3: int = 100, n_c0: int = 100):
    initial, outcomes, sol = {}, {}, {}
    for i in range(n_c3):
        m = f"c3_{i}"
        initial[m] = _snap(m, float(i), dev_share=0.10)
        outcomes[m] = i < n_c3_grads
        sol[m] = 60.0
    for i in range(n_c0):
        m = f"c0_{i}"
        initial[m] = _snap(m, float(i), dev_share=0.0)
        outcomes[m] = False
        sol[m] = 0.1
    return initial, outcomes, sol


def test_analyze_positive_survivor():
    # C3: 100 mints @10% dev, 10 grads (10%); C0: 300 mints @0 dev, 0 grads.
    # base = 10/400 = 2.5%. C3: lift = 4x, p_corr tiny -> survivor.
    # C0: lift 0x, p = 0.975^300 * 4 tiny -> negative survivor (gates 1+2+3).
    initial, outcomes, sol = _synthetic(n_c3_grads=10, n_c3=100, n_c0=300)
    res = hs.analyze(initial, outcomes, sol)
    assert res["joined"] == 400
    assert res["graduates_total"] == 10
    c3 = next(c for c in res["cells"] if c["cell"].startswith("C3"))
    assert c3["n"] == 100 and c3["k"] == 10
    assert c3["lift"] == 4.0
    assert c3["gates"] == {"n30": True, "lift2x": True, "binom": True}
    assert c3["verdict"] == "survivor"
    c0 = next(c for c in res["cells"] if c["cell"].startswith("C0"))
    assert c0["n"] == 300 and c0["k"] == 0
    assert c0["verdict"] == "survivor"   # negative direction, also clears gates
    assert sorted(res["survivors"]) == ["C0 dev_share==0", "C3 >5%"]


def test_analyze_negative_nearmiss():
    # C3: 100 @10% dev, 10 grads; C0: 50 @0 dev, 0 grads. base = 10/150 = 6.7%.
    # C3: lift 1.5x -> gate 2 fails -> "no". C0: lift 0x (gate 2 ok), n=50
    # (gate 1 ok), p = 0.933^50 * 4 ~= 0.13 -> gate 3 fails -> near-miss.
    initial, outcomes, sol = _synthetic(n_c3_grads=10, n_c3=100, n_c0=50)
    res = hs.analyze(initial, outcomes, sol)
    c3 = next(c for c in res["cells"] if c["cell"].startswith("C3"))
    assert c3["verdict"] == "no"
    c0 = next(c for c in res["cells"] if c["cell"].startswith("C0"))
    assert c0["gates"] == {"n30": True, "lift2x": True, "binom": False}
    assert c0["verdict"] == "near-miss"
    assert res["survivors"] == []
    assert len(res["near_miss"]) == 1 and res["near_miss"][0].startswith("C0")


def test_analyze_underpowered_no_claim():
    initial, outcomes, sol = {}, {}, {}
    for i in range(5):
        m = f"x_{i}"
        initial[m] = _snap(m, float(i), dev_share=0.2)
        outcomes[m] = i < 2
        sol[m] = 70.0
    res = hs.analyze(initial, outcomes, sol)
    assert res["survivors"] == [] and res["near_miss"] == []


def test_analyze_pending_and_missing_exposure():
    initial, outcomes, sol = {}, {}, {}
    initial["p1"] = _snap("p1", 1.0)                      # no outcome row -> pending
    initial["m2"] = _snap("m2", 2.0)
    outcomes["m2"] = False
    sol["m2"] = 1.0
    initial["m3"] = dict(_snap("m3", 3.0))
    del initial["m3"]["dev_share"]                       # exposure missing
    outcomes["m3"] = True
    sol["m3"] = 5.0
    res = hs.analyze(initial, outcomes, sol)
    assert res["pending_outcome"] == 1
    assert res["missing_exposure"] == 1
    assert res["joined"] == 1


def test_analyze_stratified_descriptives():
    initial, outcomes, sol = {}, {}, {}
    specs = [("h1", 0.10, True, 60.0), ("h2", 0.20, True, 70.0),
             ("h3", 0.30, False, 55.0), ("h4", 0.40, False, 80.0),
             ("l1", 0.00, False, 1.0), ("l2", 0.00, False, 2.0),
             ("l3", 0.001, True, 0.5), ("l4", 0.002, False, 3.0),
             ("ns1", 0.50, False, None)]                # missing SOL -> missing_sol
    for m, d, g, s in specs:
        initial[m] = _snap(m, 1.0, dev_share=d)
        outcomes[m] = g
        if s is not None:
            sol[m] = s
    res = hs.analyze(initial, outcomes, sol)
    assert res["joined"] == 9
    assert res["missing_sol"] == 1
    st = res["stratified"]
    assert st["sol>=50"]["dev>5%"] == {"n": 4, "k": 2}
    assert "dev<=5%" not in st["sol>=50"]               # group absent, not zeroed
    assert st["sol<50"]["dev<=5%"] == {"n": 4, "k": 1}
    assert "dev>5%" not in st["sol<50"]


# --------------------------------------------------------------------------- #
# rendering + log
# --------------------------------------------------------------------------- #
def test_render_contains_verdict_and_stratified():
    initial = {"m1": _snap("m1", 1.0, dev_share=0.0)}
    outcomes = {"m1": False}
    res = hs.analyze(initial, outcomes, {"m1": 1.0})
    text = hs.render(res)
    assert "VERDICT" in text
    assert "C0 dev_share==0" in text
    assert "flow-stratified" in text


def test_append_log_creates_header_and_entry(tmp_path):
    log = tmp_path / "log.md"
    initial = {"m1": _snap("m1", 1.0, dev_share=0.06), "m2": _snap("m2", 2.0)}
    outcomes = {"m1": True, "m2": False}
    res = hs.analyze(initial, outcomes, {"m1": 60.0, "m2": 0.5})
    hs.append_log(res, log)
    text = log.read_text()
    assert text.startswith("# R4 holder study")
    assert "## Run" in text
    assert "strat sol>=50" in text
    # second append keeps both entries
    hs.append_log(res, log)
    assert log.read_text().count("## Run") == 2