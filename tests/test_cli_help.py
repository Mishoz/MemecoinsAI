"""Regression guard: every tool CLI must parse --help cleanly.

Catches argparse misconfigurations and import-time breakage that unit tests
(which import modules directly) can miss. Runs offline; each subprocess just
builds the parser and exits.
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ['backtest.py', 'scanner.py', 'sentinel.py', 'sentiment_analysis.py',
         'alerts.py', 'market_data_stream.py', 'order_executor.py',
         'persistence.py', 'rug_check.py', 'dashboard.py', 'watcher.py',
         'pumpfun_scanner.py', 'market_study.py', 'pattern_study.py', 'kol_monitor.py',
         'pattern_watch.py', 'launch_tracker.py', 'social_capture.py', 'tweet_fetch.py',
        'pump_sniffer.py']


@pytest.mark.parametrize('tool', TOOLS)
def test_cli_help_ok(tool):
    proc = subprocess.run([sys.executable, tool, '--help'], cwd=ROOT,
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, f"{tool} --help failed: {proc.stderr[-400:]}"
    assert 'usage:' in proc.stdout