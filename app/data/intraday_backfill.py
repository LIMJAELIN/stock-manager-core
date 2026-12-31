from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.common.types import Bar


def _to_float(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value or "").strip().replace(",", "")
    if not text:
        return 0.0
    try:
        return float(text)
    except Exception:
        return 0.0


def _normalize_trade_date(trade_date: str) -> str:
    text = str(trade_date or "").strip()
    if len(text) == 8 and text.isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:]}"
    return text


def _normalize_hhmmss(value: Any) -> str:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if len(digits) >= 6:
        return digits[:6]
    if len(digits) == 4:
        return f"{digits}00"
    return ""


def normalize_kis_intraday_rows(
    *,
    symbol: str,
    trade_date: str,
    rows: list[dict[str, Any]],
    timezone_name: str = "Asia/Seoul",
) -> list[Bar]:
    code = str(symbol or "").upper().strip()
    if not code:
        return []
    trade_date_key = _normalize_trade_date(trade_date)
    if not trade_date_key:
        return []
    tz = ZoneInfo(timezone_name)
    dedup: dict[int, Bar] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        hhmmss = _normalize_hhmmss(
            row.get("stck_cntg_hour")
            or row.get("stck_bsop_time")
            or row.get("stck_bsop_hour")
            or row.get("cntg_hour")
            or row.get("hour")
        )
        if not hhmmss:
            continue
        try:
            dt = datetime.fromisoformat(
                f"{trade_date_key}T{hhmmss[:2]}:{hhmmss[2:4]}:{hhmmss[4:6]}"
            ).replace(tzinfo=tz)
        except Exception:
            continue
        open_price = _to_float(row.get("stck_oprc") or row.get("open"))
        high_price = _to_float(row.get("stck_hgpr") or row.get("high"))
        low_price = _to_float(row.get("stck_lwpr") or row.get("low"))
        close_price = _to_float(
            row.get("stck_prpr") or row.get("stck_clpr") or row.get("close") or row.get("current_price")
        )
        volume = _to_float(row.get("cntg_vol") or row.get("volume") or row.get("acml_vol"))
        price_candidates = [price for price in (open_price, high_price, low_price, close_price) if price > 0.0]
        if not price_candidates:
            continue
        if open_price <= 0.0:
            open_price = float(close_price or price_candidates[0])
        if close_price <= 0.0:
            close_price = float(open_price)
        if high_price <= 0.0:
            high_price = max(price_candidates)
        high_price = max(high_price, open_price, close_price)
        low_candidates = [price for price in (low_price, open_price, close_price) if price > 0.0]
        low_price = min(low_candidates) if low_candidates else min(price_candidates)
        bar_start_ts = int(dt.timestamp())
        dedup[bar_start_ts] = Bar(
            symbol=code,
            start_ts=float(bar_start_ts),
            end_ts=float(bar_start_ts + 60),
            open=float(open_price),
            high=float(high_price),
            low=float(low_price),
            close=float(close_price),
            volume=max(0.0, float(volume)),
        )
    return [dedup[key] for key in sorted(dedup)]


def aggregate_bars(*, bars: list[Bar], interval_sec: int) -> list[Bar]:
    if not bars:
        return []
    step = max(60, int(interval_sec))
    grouped: dict[int, Bar] = {}
    order: list[int] = []
    for bar in sorted(bars, key=lambda item: (float(item.start_ts), float(item.end_ts))):
        bucket_start = int(float(bar.start_ts) // step) * step
        current = grouped.get(bucket_start)
        if current is None:
            grouped[bucket_start] = Bar(
                symbol=str(bar.symbol or "").upper().strip(),
                start_ts=float(bucket_start),
                end_ts=float(bucket_start + step),
                open=float(bar.open),
                high=float(bar.high),
                low=float(bar.low),
                close=float(bar.close),
                volume=max(0.0, float(bar.volume)),
            )
            order.append(bucket_start)
            continue
        current.high = max(float(current.high), float(bar.high), float(bar.open), float(bar.close))
        current.low = min(float(current.low), float(bar.low), float(bar.open), float(bar.close))
        current.close = float(bar.close)
        current.end_ts = max(float(current.end_ts), float(bucket_start + step))
        current.volume = max(0.0, float(current.volume) + max(0.0, float(bar.volume)))
    return [grouped[key] for key in sorted(order)]
