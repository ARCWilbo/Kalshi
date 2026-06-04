import os
import base64
from pathlib import Path
from datetime import datetime
from typing import Optional

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.backends import default_backend
from dotenv import load_dotenv

# Load .env from the same directory as this file regardless of cwd
load_dotenv(Path(__file__).parent / ".env")

BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"

# env var names as they appear in .env
_ENV_KEY = "api_key"
_ENV_PRIVATE_KEY = "private_key_pem"


class KalshiClient:
    def __init__(self, api_key: Optional[str] = None, private_key_pem: Optional[str] = None):
        self.api_key = api_key or os.getenv(_ENV_KEY)
        raw_key = private_key_pem or os.getenv(_ENV_PRIVATE_KEY, "").strip('"')

        if not self.api_key or not raw_key:
            raise ValueError("Missing api_key or private_key. Set them in .env or pass directly.")

        self._private_key = serialization.load_pem_private_key(
            raw_key.strip().encode(),
            password=None,
            backend=default_backend(),
        )
        self.session = requests.Session()

    # ------------------------------------------------------------------ #
    # Auth                                                                 #
    # ------------------------------------------------------------------ #

    def _sign(self, timestamp_ms: int, method: str, path: str) -> str:
        """RSA-SHA256 signature over '<timestamp_ms><METHOD><path>'."""
        message = f"{timestamp_ms}{method.upper()}{path}".encode()
        signature = self._private_key.sign(message, padding.PKCS1v15(), hashes.SHA256())
        return base64.b64encode(signature).decode()

    def _headers(self, method: str, path: str) -> dict:
        ts = int(datetime.utcnow().timestamp() * 1000)
        return {
            "Content-Type": "application/json",
            "KALSHI-ACCESS-KEY": self.api_key,
            "KALSHI-ACCESS-TIMESTAMP": str(ts),
            "KALSHI-ACCESS-SIGNATURE": self._sign(ts, method, path),
        }

    # ------------------------------------------------------------------ #
    # Internal request helper                                              #
    # ------------------------------------------------------------------ #

    def _request(self, method: str, endpoint: str, params: dict = None, json: dict = None) -> dict:
        path = f"/trade-api/v2{endpoint}"
        url = f"{BASE_URL}{endpoint}"
        headers = self._headers(method, path)
        resp = self.session.request(method, url, headers=headers, params=params, json=json)
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------ #
    # Markets                                                              #
    # ------------------------------------------------------------------ #

    def get_markets(self, limit: int = 20, cursor: str = None, status: str = None,
                    series_ticker: str = None, **kwargs) -> dict:
        """List markets with optional filters."""
        params = {"limit": limit}
        if cursor:
            params["cursor"] = cursor
        if status:
            params["status"] = status
        if series_ticker:
            params["series_ticker"] = series_ticker
        params.update(kwargs)
        return self._request("GET", "/markets", params=params)

    def get_market(self, ticker: str) -> dict:
        """Fetch a single market by its ticker (contract ID)."""
        return self._request("GET", f"/markets/{ticker}")

    def get_market_orderbook(self, ticker: str, depth: int = 10) -> dict:
        """Fetch the order book for a market."""
        return self._request("GET", f"/markets/{ticker}/orderbook", params={"depth": depth})

    def get_market_trades(self, ticker: str, limit: int = 50, cursor: str = None) -> dict:
        """Fetch recent trades for a market."""
        params = {"ticker": ticker, "limit": limit}
        if cursor:
            params["cursor"] = cursor
        return self._request("GET", "/markets/trades", params=params)

    def get_series(self, series_ticker: str) -> dict:
        """Fetch a series (group of related markets)."""
        return self._request("GET", f"/series/{series_ticker}")

    # ------------------------------------------------------------------ #
    # Account                                                              #
    # ------------------------------------------------------------------ #

    def get_balance(self) -> dict:
        """Fetch account balance."""
        return self._request("GET", "/portfolio/balance")
