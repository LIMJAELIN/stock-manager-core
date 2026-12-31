"""틱을 고정 주기 봉으로 집계한다."""

from __future__ import annotations

from collections import deque
from dataclasses import replace

from app.common.types import Bar, TickEvent


class BarBuilder:
    """틱 이벤트를 interval 기준 봉으로 변환한다."""

    def __init__(self, *, interval_sec: int = 60, max_bars: int = 500) -> None:
        self.interval_sec = max(1, int(interval_sec))
        self.max_bars = max(50, int(max_bars))
        self._current_by_symbol: dict[str, Bar] = {}
        self._history_by_symbol: dict[str, deque[Bar]] = {}

    def _ensure_history(self, symbol: str) -> deque[Bar]:
        history = self._history_by_symbol.get(symbol)
        if history is None:
            history = deque(maxlen=self.max_bars)
            self._history_by_symbol[symbol] = history
        return history

    def ingest(self, tick: TickEvent) -> list[Bar]:
        code = str(tick.symbol or "").upper().strip()
        if not code:
            return []
        bucket_start = float(int(float(tick.ts) // self.interval_sec) * self.interval_sec)
        current = self._current_by_symbol.get(code)
        closed: list[Bar] = []
        if current is None:
            self._current_by_symbol[code] = Bar(
                symbol=code,
                start_ts=bucket_start,
                end_ts=float(tick.ts),
                open=float(tick.price),
                high=float(tick.price),
                low=float(tick.price),
                close=float(tick.price),
                volume=max(0.0, float(tick.volume_delta)),
            )
            return closed

        if int(current.start_ts) == int(bucket_start):
            current.high = max(float(current.high), float(tick.price))
            current.low = min(float(current.low), float(tick.price))
            current.close = float(tick.price)
            current.end_ts = float(tick.ts)
            current.volume = max(0.0, float(current.volume) + max(0.0, float(tick.volume_delta)))
            return closed

        # 새로운 봉 시작: 이전 봉을 닫아서 이력에 적재한다.
        history = self._ensure_history(code)
        history.append(replace(current))
        closed.append(replace(current))
        self._current_by_symbol[code] = Bar(
            symbol=code,
            start_ts=bucket_start,
            end_ts=float(tick.ts),
            open=float(tick.price),
            high=float(tick.price),
            low=float(tick.price),
            close=float(tick.price),
            volume=max(0.0, float(tick.volume_delta)),
        )
        return closed

    def get_bars(self, *, symbol: str, include_current: bool = True, limit: int = 300) -> list[Bar]:
        code = str(symbol or "").upper().strip()
        if not code:
            return []
        history = list(self._history_by_symbol.get(code, []))
        if include_current:
            current = self._current_by_symbol.get(code)
            if current is not None:
                history.append(current)
        if limit > 0:
            history = history[-int(limit) :]
        return [replace(bar) for bar in history]

    def replace_history(self, *, symbol: str, bars: list[Bar], current_bar: Bar | None = None) -> None:
        code = str(symbol or "").upper().strip()
        if not code:
            return
        history = self._ensure_history(code)
        history.clear()
        for bar in list(bars)[-self.max_bars :]:
            history.append(replace(bar))
        if current_bar is None:
            self._current_by_symbol.pop(code, None)
            return
        self._current_by_symbol[code] = replace(current_bar)
