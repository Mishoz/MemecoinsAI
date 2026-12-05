"""Tests for the hot-token scanner (pure ranking logic, offline)."""
import scanner


def _tickers():
    return [
        {'symbol': 'DOGE/USDT', 'last': 0.1, 'percentageChange': 12.5, 'quoteVolume': 1e8},
        {'symbol': 'PEPE/USDT', 'last': 0.001, 'percentageChange': 40.0, 'quoteVolume': 5e7},
        {'symbol': 'BTC/USDT', 'last': 43000, 'percentageChange': -2.0, 'quoteVolume': 9e9},
        {'symbol': 'BTC/USDC', 'last': 43000, 'percentageChange': 99.0, 'quoteVolume': 1e6},
        {'symbol': 'DOGE/USD', 'last': 0.1, 'percentageChange': 99.0, 'quoteVolume': 1e6},
        {'symbol': 'STX/USDT', 'last': 2.0, 'percentageChange': None, 'quoteVolume': 0},
        {'symbol': 'BTCDOWN/USDT', 'last': 1.0, 'percentageChange': 50.0, 'quoteVolume': 1e5},
    ]


def test_rank_gainers_sorted_desc_and_filtered():
    movers = scanner.rank_movers(_tickers(), direction='gainers', limit=10)
    # Only USDT pairs, no leveraged tokens, no None pct.
    assert [m['symbol'] for m in movers] == ['PEPE/USDT', 'DOGE/USDT', 'BTC/USDT']
    assert movers[0]['pct_change'] == 40.0


def test_rank_losers_sorted_asc():
    movers = scanner.rank_movers(_tickers(), direction='losers', limit=10)
    assert movers[0]['symbol'] == 'BTC/USDT'  # -2.0 is the only negative USDT pair


def test_rank_respects_limit():
    assert len(scanner.rank_movers(_tickers(), limit=1)) == 1


def test_rank_empty_input():
    assert scanner.rank_movers([]) == []


def test_rank_missing_pct_skipped():
    movers = scanner.rank_movers([{'symbol': 'X/USDT', 'percentageChange': None}], limit=5)
    assert movers == []


def test_pct_change_prefers_percentage_change_field():
    t = {'percentageChange': 5.0, 'percentage': 99.0, 'last': 2.0, 'open': 1.0}
    assert scanner._pct_change(t) == 5.0


def test_pct_change_falls_back_to_percentage_field():
    t = {'percentage': -3.5, 'last': 2.0, 'open': 1.0}
    assert scanner._pct_change(t) == -3.5


def test_pct_change_falls_back_to_open_last():
    t = {'last': 110.0, 'open': 100.0}
    assert scanner._pct_change(t) == 10.0


def test_pct_change_none_when_nothing_available():
    assert scanner._pct_change({'last': 1.0}) is None


def test_rank_uses_percentage_field_like_live_ccxt():
    # Live ccxt 4.x binance returns 'percentage' (not 'percentageChange').
    tickers = [{'symbol': 'PEPE/USDT', 'last': 0.001, 'percentage': 40.0,
                'quoteVolume': 5e7}]
    movers = scanner.rank_movers(tickers, limit=5)
    assert movers[0]['pct_change'] == 40.0


def test_format_report_contains_sections():
    movers = scanner.rank_movers(_tickers(), limit=3)
    trending = [{'name': 'Pepe', 'symbol': 'PEPE', 'market_cap_rank': 50,
                 'price_change_24h': 12.3}]
    report = scanner.format_report(movers, trending, direction='gainers')
    assert 'Hot tokens' in report
    assert 'PEPE/USDT' in report
    assert 'Trending on CoinGecko' in report
    assert 'Pepe (PEPE) #50' in report


def test_format_report_empty_trending():
    report = scanner.format_report([], [], direction='gainers')
    assert 'Trending' not in report
    assert 'top 0 gainers' in report


def _mover(symbol, pct, volume=1e6):
    return {'symbol': symbol, 'last': 1.0, 'pct_change': pct,
            'volume': volume}


def test_fetch_top_movers_multi_merges_by_base(monkeypatch):
    def fake_fetch(name, quote='USDT', limit=10, direction='gainers', min_volume=0.0):
        if name == 'binance':
            return [_mover('BTC/USDT', 5.0), _mover('MEME/USDT', 20.0)]
        return [_mover('MEME/USDT', 65.0), _mover('FLOKI/USDT', 30.0)]

    monkeypatch.setattr(scanner, 'fetch_top_movers', fake_fetch)
    movers = scanner.fetch_top_movers_multi(['binance', 'mexc'], limit=10)
    bases = [m['symbol'].split('/')[0] for m in movers]
    assert bases == ['MEME', 'FLOKI', 'BTC']  # sorted by pct desc
    meme = next(m for m in movers if m['symbol'].endswith('MEME/USDT'))
    assert meme['pct_change'] == 65.0  # biggest move kept
    assert meme['exchange'] == 'mexc'  # tagged with the source


def test_fetch_top_movers_multi_limit_and_losers(monkeypatch):
    def fake_fetch(name, quote='USDT', limit=10, direction='gainers', min_volume=0.0):
        if name == 'binance':
            return [_mover('AAA/USDT', -5.0), _mover('BBB/USDT', -50.0)]
        return [_mover('BBB/USDT', -8.0), _mover('CCC/USDT', -90.0)]

    monkeypatch.setattr(scanner, 'fetch_top_movers', fake_fetch)
    movers = scanner.fetch_top_movers_multi(['binance', 'mexc'], limit=2,
                                            direction='losers')
    assert len(movers) == 2
    assert movers[0]['pct_change'] == -90.0  # biggest loser first
    assert movers[0]['symbol'].startswith('CCC')
    assert movers[1]['pct_change'] == -50.0  # BBB keeps the larger drop


def test_fetch_top_movers_multi_empty_when_all_fail(monkeypatch):
    monkeypatch.setattr(scanner, 'fetch_top_movers',
                        lambda *a, **k: [])
    assert scanner.fetch_top_movers_multi(['binance', 'mexc']) == []


def test_format_report_shows_exchange_tag():
    movers = [{'symbol': 'DOGE/USDT', 'last': 0.1, 'pct_change': 12.0,
               'volume': 5e6, 'exchange': 'mexc'}]
    report = scanner.format_report(movers, [], direction='gainers')
    assert '[mexc]' in report

def test_rank_movers_min_volume_filter():
    tickers = [
        {'symbol': 'LOW/USDT', 'last': 1.0, 'percentage': 99.0, 'quoteVolume': 500.0},
        {'symbol': 'BIG/USDT', 'last': 2.0, 'percentage': 10.0, 'quoteVolume': 5_000_000.0},
        {'symbol': 'NA/USDT', 'last': 3.0, 'percentage': 50.0, 'quoteVolume': None},
    ]
    ranked = scanner.rank_movers(tickers, min_volume=100_000.0)
    assert [m['symbol'] for m in ranked] == ['BIG/USDT']


def test_rank_movers_min_volume_zero_keeps_all():
    tickers = [
        {'symbol': 'LOW/USDT', 'last': 1.0, 'percentage': 99.0, 'quoteVolume': 500.0},
        {'symbol': 'BIG/USDT', 'last': 2.0, 'percentage': 10.0, 'quoteVolume': 5_000_000.0},
    ]
    ranked = scanner.rank_movers(tickers, min_volume=0.0)
    assert len(ranked) == 2
