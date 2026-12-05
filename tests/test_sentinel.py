"""Tests for the sentinel cycle orchestrator (offline; all feeds stubbed)."""
import sentinel


def _stub_feeds(monkeypatch, movers=None, signals=None, rug_rows=None):
    """Replace every network-backed feed with deterministic stubs."""
    monkeypatch.setattr(
        sentinel, 'fetch_top_movers_multi',
        lambda names, limit=10, **kw: (movers if movers is not None else
                                       [{'symbol': 'AAA/USDT',
                                         'pct_change': 42.0,
                                         'exchange': 'mexc'}]))
    monkeypatch.setattr(
        sentinel, 'collect_social_data',
        lambda tokens: (signals if signals is not None else
                        {'AAA/USDT': {'price_change_24h_pct': 42.0,
                                      'price_change_7d_pct': 10.0,
                                      'volume_24h_usd': 1e6,
                                      'social_proxy_score': 44.5}}))
    monkeypatch.setattr(
        sentinel, 'assess_query',
        lambda query, limit=10: (rug_rows if rug_rows is not None else
                                 [{'symbol': query, 'chain': 'eth',
                                   'risk': 'medium', 'liquidity_usd': 5e4,
                                   'age_days': 40.0, 'trades_24h': 90,
                                   'flags': ['thin_liquidity_vs_fdv']}]))


def test_run_cycle_assembles_all_sections(monkeypatch):
    _stub_feeds(monkeypatch)
    report = sentinel.run_cycle(top=1)
    assert report['movers'][0]['symbol'] == 'AAA/USDT'
    assert report['velocity']['AAA/USDT'] == 44.5
    # 44.5 >= threshold 5.0 -> SPIKE alert present
    assert any('AAA/USDT' in a for a in report['alerts'])
    assert report['rug'] is not None
    assert report['rug'][0]['risk'] == 'medium'


def test_run_cycle_no_rug_skips_screen(monkeypatch):
    _stub_feeds(monkeypatch)

    def boom(query, limit=10):
        raise AssertionError('assess_query must not be called with --no-rug')

    monkeypatch.setattr(sentinel, 'assess_query', boom)
    report = sentinel.run_cycle(top=1, rug=False)
    assert report['rug'] is None


def test_run_cycle_rug_failure_does_not_kill_cycle(monkeypatch):
    _stub_feeds(monkeypatch)

    def boom(query, limit=10):
        raise OSError('dexscreener down')

    monkeypatch.setattr(sentinel, 'assess_query', boom)
    report = sentinel.run_cycle(top=1)
    assert report['rug'] is None
    assert report['velocity']  # rest of the cycle completed


def test_run_cycle_empty_movers_short_circuits(monkeypatch):
    _stub_feeds(monkeypatch, movers=[], signals={})
    report = sentinel.run_cycle(top=3)
    assert report['movers'] == []
    assert report['velocity'] == {}
    assert report['alerts'] == []
    assert report['rug'] is None


def test_run_cycle_alert_path(monkeypatch):
    import alerts as alerts_module

    _stub_feeds(monkeypatch)
    sent = []

    class FakeAlerter:
        def send_velocity_alerts(self, alert_list):
            sent.append(alert_list)
            return len(alert_list)

    monkeypatch.setattr(alerts_module, 'TelegramAlerter', FakeAlerter)
    report = sentinel.run_cycle(top=1, alert=True)
    assert report['alerted'] == len(report['alerts']) > 0
    assert sent and sent[0] == report['alerts']


def test_format_report_renders_sections(monkeypatch):
    _stub_feeds(monkeypatch)
    text = sentinel.format_report(sentinel.run_cycle(top=1))
    assert 'Sentinel cycle' in text
    assert 'AAA/USDT' in text
    assert '+42.00%' in text
    assert 'Sentiment velocity' in text
    assert 'Rug screen' in text

def test_cli_loop_runs_capped_cycles(monkeypatch, capsys):
    import sys

    calls = []

    def fake_cycle(top=3, rug=True, alert=False, min_volume=0.0):
        calls.append(top)
        return {'movers': [], 'velocity': {}, 'alerts': [], 'rug': None}

    monkeypatch.setattr(sentinel, 'run_cycle', fake_cycle)
    monkeypatch.setattr(sentinel.time, 'sleep', lambda s: None)
    monkeypatch.setattr(sys, 'argv',
                        ['sentinel.py', '--loop', '0.01', '--cycles', '2'])
    sentinel.main()
    assert len(calls) == 2


def test_cli_single_cycle_when_loop_zero(monkeypatch):
    import sys

    calls = []
    monkeypatch.setattr(
        sentinel, 'run_cycle',
        lambda top=3, rug=True, alert=False, min_volume=0.0: calls.append(1) or
        {'movers': [], 'velocity': {}, 'alerts': [], 'rug': None})
    monkeypatch.setattr(sys, 'argv', ['sentinel.py'])
    sentinel.main()
    assert len(calls) == 1
