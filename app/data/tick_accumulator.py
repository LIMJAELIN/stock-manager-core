"""체결 스냅샷을 증분 틱으로 변환한다."""

from __future__ import annotations

from dataclasses import dataclass
import time

from app.common.types import TickEvent


@dataclass(slots=True)
class _TickState:
    last_ts: float
    last_price: float
    last_cumulative_volume: float


class TickAccumulator:
    """누적 거래량 기반으로 틱 증분 거래량을 계산한다."""

    def __init__(self) -> None:
        self._state_by_symbol: dict[str, _TickState] = {}

    def ingest(
        self,
        *,
        symbol: str,
        price: float,
        cumulative_volume: float,
        ts: float | None = None,
    ) -> TickEvent | None:
        code = str(symbol or "").upper().strip()
        px = float(price or 0.0)
        if not code or px <= 0.0:
            return None

        now_ts = float(ts or 0.0)
        if now_ts <= 0.0:
            now_ts = time.time()
        cum = max(0.0, float(cumulative_volume or 0.0))

        prev = self._state_by_symbol.get(code)
        if prev is None:
            delta = cum
        else:
            if cum >= prev.last_cumulative_volume:
                delta = cum - prev.last_cumulative_volume
            else:
                # 장중 누적값 리셋(재연결/세션 전환) 케이스는 현재 누적치를 증분으로 본다.
                delta = cum
            if now_ts <= prev.last_ts and abs(px - prev.last_price) < 1e-12 and delta <= 0.0:
                return None

        event = TickEvent(
            symbol=code,
            ts=now_ts,
            price=px,
            cumulative_volume=cum,
            volume_delta=max(0.0, delta),
        )
        self._state_by_symbol[code] = _TickState(
            last_ts=now_ts,
            last_price=px,
            last_cumulative_volume=cum,
        )
        return event

