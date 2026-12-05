"""Shared pytest fixtures: repo root on sys.path + network availability."""
import os
import socket
import sys
import urllib.request

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

# Public ping endpoints per registry exchange. A TCP-open check is not enough:
# geo-restricted CI runners connect fine but get HTTP 451 from Binance.
EXCHANGE_PING_URLS = {
    'binance': 'https://api.binance.com/api/v3/ping',
    'mexc': 'https://api.mexc.com/api/v3/ping',
}


def _host_reachable(host: str, port: int = 443, timeout: float = 3.0) -> bool:
    """Return True if a TCP connection to host:port succeeds."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _api_responds(url: str, timeout: float = 6.0) -> bool:
    """True only when the API returns HTTP 200 (451/403/offline all False)."""
    try:
        request = urllib.request.Request(url,
                                         headers={'User-Agent': 'MemecoinsAI-tests'})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status == 200
    except Exception:
        return False


@pytest.fixture(scope='session')
def network_available() -> bool:
    """True when the Binance public API actually responds 200 (smoke tests
    skip otherwise — covers offline AND geo-restricted runners)."""
    return _api_responds(EXCHANGE_PING_URLS['binance'])


@pytest.fixture(scope='session')
def reachable_exchange():
    """Name of the first registry exchange whose public API responds 200,
    or None when none do (offline / geo-restricted runner)."""
    for name, url in EXCHANGE_PING_URLS.items():
        if _api_responds(url):
            return name
    return None


@pytest.fixture(scope='session')
def coingecko_available() -> bool:
    """True when CoinGecko is reachable (sentiment smoke tests skip otherwise)."""
    return _host_reachable('api.coingecko.com')