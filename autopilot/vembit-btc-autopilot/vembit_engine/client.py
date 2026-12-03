"""Stdlib REST client for the Vembit Trading API (https://vembit.com/api/v1)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

BASE_URL = "https://vembit.com"


class VembitClient:
    """HTTP client for Vembit market data, account inspection, and order execution."""

    def __init__(self, api_key: Optional[str] = None, base_url: str = BASE_URL, timeout: int = 15) -> None:
        self.api_key = (api_key or os.getenv("VEMBIT_API_KEY") or "").strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str, body: Optional[Dict[str, Any]] = None, auth: bool = True) -> Any:
        url = f"{self.base_url}{path}"
        headers = {
            "Accept": "application/json",
            "User-Agent": "vembit-btc-autopilot/1.0",
        }
        if auth and self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def ping(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/ping", auth=False)

    def get_account(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/account", auth=True)

    def get_positions(self) -> List[Dict[str, Any]]:
        res = self._request("GET", "/api/v1/positions", auth=True)
        return list(res.get("positions") or [])

    def get_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        res = self._request("GET", f"/api/v1/history?limit={int(limit)}", auth=True)
        return list(res.get("trades") or res.get("history") or [])

    def get_ticker(self, symbol: str = "BTCUSD") -> Dict[str, Any]:
        q = urllib.parse.urlencode({"symbol": symbol})
        res = self._request("GET", f"/api/v1/ticker?{q}", auth=True)
        tickers = res.get("tickers") or []
        return dict(tickers[0]) if tickers else dict(res)

    def get_candles(self, symbol: str = "BTCUSD", interval: str = "1h", limit: int = 100) -> List[Dict[str, Any]]:
        q = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": int(limit)})
        res = self._request("GET", f"/api/v1/candles?{q}", auth=True)
        return list(res.get("candles") or [])

    def place_order(
        self,
        symbol: str,
        side: str,
        margin: float,
        leverage: int,
        tp: float,
        sl: float,
        client_order_id: str,
    ) -> Dict[str, Any]:
        payload = {
            "symbol": symbol,
            "side": side,
            "margin": round(float(margin), 2),
            "leverage": int(leverage),
            "tp": round(float(tp), 2),
            "sl": round(float(sl), 2),
            "clientOrderId": client_order_id[:64],
        }
        return self._request("POST", "/api/v1/orders", body=payload, auth=True)
