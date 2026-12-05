"""Tests for the config layer (exchange registry, env loading)."""
import ccxt

import config


def test_registry_has_binance_and_mexc():
    assert set(config.get_exchange_names()) >= {'binance', 'mexc'}


def test_build_exchange_returns_ccxt_instance():
    exchange = config.build_exchange('binance')
    assert isinstance(exchange, ccxt.Exchange)
    exchange.close()


def test_build_exchange_unknown_returns_none():
    assert config.build_exchange('not-an-exchange') is None


def test_load_env_file_missing_is_not_an_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config.load_env_file('.env')  # must not raise


def test_load_env_file_sets_variables(tmp_path, monkeypatch):
    import os
    monkeypatch.chdir(tmp_path)
    (tmp_path / '.env').write_text(
        '# comment line\nMEMECOINS_DEMO_SETTING=demo-on\nBLANK_VALUE=\n')
    monkeypatch.delenv('MEMECOINS_DEMO_SETTING', raising=False)
    config.load_env_file('.env')
    assert os.environ['MEMECOINS_DEMO_SETTING'] == 'demo-on'
    # Blank values are loaded as empty strings, not skipped.
    assert os.environ['BLANK_VALUE'] == ''


def test_load_env_file_does_not_override_existing(tmp_path, monkeypatch):
    import os
    monkeypatch.chdir(tmp_path)
    (tmp_path / '.env').write_text('MEMECOINS_DEMO_SETTING=from-file\n')
    monkeypatch.setenv('MEMECOINS_DEMO_SETTING', 'from-env')
    config.load_env_file('.env')
    assert os.environ['MEMECOINS_DEMO_SETTING'] == 'from-env'


def test_dry_run_default_is_safe():
    assert config.DRY_RUN_DEFAULT is True


def test_risk_limits_present():
    for key in ('max_drawdown_pct', 'stop_loss_pct', 'take_profit_pct',
                'max_position_pct'):
        assert key in config.RISK_LIMITS