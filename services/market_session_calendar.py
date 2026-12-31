"""거래일/장세션 캘린더 로더."""

from __future__ import annotations

import csv
import logging
import time
from dataclasses import dataclass
from datetime import date, datetime, time as dt_time
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SessionRule:
    """특정 거래일의 장세션 오버라이드 규칙."""

    market: str
    trade_date: date
    is_open: bool
    pre_open_start: dt_time | None
    open_time: dt_time | None
    close_time: dt_time | None
    post_close_end: dt_time | None
    after_hours_end: dt_time | None


class MarketSessionCalendar:
    """CSV 기반 장세션(휴장/조기폐장/예외개장) 공급기."""

    def __init__(
        self,
        *,
        csv_path: str,
        enabled: bool = True,
        reload_interval_sec: int = 300,
    ) -> None:
        self.csv_path = Path(csv_path)
        self.enabled = bool(enabled)
        self.reload_interval_sec = max(10, int(reload_interval_sec))
        self._rules: dict[tuple[str, date], SessionRule] = {}
        self._last_reload_ts = 0.0
        self._last_mtime_ns = -1

    @staticmethod
    def _normalize_market(raw: Any) -> str:
        key = str(raw or "ALL").strip().upper()
        if key in {"KR", "US", "ALL"}:
            return key
        return "ALL"

    @staticmethod
    def _parse_date(raw: Any) -> date | None:
        text = str(raw or "").strip()
        if not text or text.startswith("#"):
            return None
        try:
            return datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            return None

    @staticmethod
    def _parse_time(raw: Any) -> dt_time | None:
        text = str(raw or "").strip()
        if not text:
            return None
        if ":" in text:
            parts = text.split(":")
            if len(parts) != 2:
                return None
            try:
                hh = int(parts[0])
                mm = int(parts[1])
            except ValueError:
                return None
        else:
            if len(text) != 4 or not text.isdigit():
                return None
            hh = int(text[:2])
            mm = int(text[2:])
        if hh < 0 or hh > 23 or mm < 0 or mm > 59:
            return None
        return dt_time(hour=hh, minute=mm)

    @staticmethod
    def _parse_open_flag(raw: Any) -> bool:
        text = str(raw if raw is not None else "1").strip().lower()
        if text in {"0", "false", "off", "no", "n"}:
            return False
        return True

    def _reload_if_needed(self) -> None:
        if not self.enabled:
            self._rules = {}
            return

        now_ts = time.time()
        if now_ts - self._last_reload_ts < float(self.reload_interval_sec):
            return
        self._last_reload_ts = now_ts

        if not self.csv_path.exists():
            self._rules = {}
            self._last_mtime_ns = -1
            return

        try:
            mtime_ns = int(self.csv_path.stat().st_mtime_ns)
        except OSError:
            self._rules = {}
            self._last_mtime_ns = -1
            return

        if mtime_ns == self._last_mtime_ns:
            return

        parsed: dict[tuple[str, date], SessionRule] = {}
        try:
            with open(self.csv_path, encoding="utf-8", newline="") as fp:
                reader = csv.DictReader(fp)
                for row in reader:
                    if not isinstance(row, dict):
                        continue
                    trade_date = self._parse_date(row.get("date"))
                    if trade_date is None:
                        continue
                    market = self._normalize_market(row.get("market", "ALL"))
                    is_open = self._parse_open_flag(row.get("is_open", "1"))
                    rule = SessionRule(
                        market=market,
                        trade_date=trade_date,
                        is_open=is_open,
                        pre_open_start=self._parse_time(row.get("pre_open_start", "")),
                        open_time=self._parse_time(row.get("open_time", "")),
                        close_time=self._parse_time(row.get("close_time", "")),
                        post_close_end=self._parse_time(row.get("post_close_end", "")),
                        after_hours_end=self._parse_time(row.get("after_hours_end", "")),
                    )
                    parsed[(market, trade_date)] = rule
        except Exception as exc:
            logger.warning("장세션 캘린더 로드 실패: path=%s err=%s", self.csv_path, exc)
            self._rules = {}
            self._last_mtime_ns = -1
            return

        self._rules = parsed
        self._last_mtime_ns = mtime_ns

    def resolve_rule(self, *, market: str, trade_date: date) -> SessionRule | None:
        self._reload_if_needed()
        if not self.enabled:
            return None
        market_key = self._normalize_market(market)
        direct = self._rules.get((market_key, trade_date))
        if direct is not None:
            return direct
        return self._rules.get(("ALL", trade_date))
