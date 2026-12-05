"""Shared pytest fixtures: repo root on sys.path + network availability."""
import os
import socket
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


def _host_reachable(host: str, port: int = 443, timeout: float = 3.0) -> bool:
    """Return True if a TCP connection to host:port succeeds."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


@pytest.fixture(scope='session')
def network_available() -> bool:
    """True when public exchange APIs are reachable (smoke tests skip otherwise)."""
    return _host_reachable('api.binance.com')


@pytest.fixture(scope='session')
def coingecko_available() -> bool:
    """True when CoinGecko is reachable (sentiment smoke tests skip otherwise)."""
    return _host_reachable('api.coingecko.com')