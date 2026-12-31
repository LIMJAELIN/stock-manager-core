from __future__ import annotations

from app.common.types import TickEvent
from app.data.bar_builder import BarBuilder


def test_bar_builder_closes_previous_bar_on_new_bucket() -> None:
    builder = BarBuilder(interval_sec=60, max_bars=20)

    ticks = [
        TickEvent(symbol="DEMO01", ts=0.0, price=100.0, cumulative_volume=10.0, volume_delta=10.0),
        TickEvent(symbol="DEMO01", ts=30.0, price=102.0, cumulative_volume=15.0, volume_delta=5.0),
        TickEvent(symbol="DEMO01", ts=61.0, price=101.0, cumulative_volume=20.0, volume_delta=5.0),
    ]

    closed0 = builder.ingest(ticks[0])
    closed1 = builder.ingest(ticks[1])
    closed2 = builder.ingest(ticks[2])

    assert closed0 == []
    assert closed1 == []
    assert len(closed2) == 1
    first_bar = closed2[0]
    assert first_bar.open == 100.0
    assert first_bar.high == 102.0
    assert first_bar.low == 100.0
    assert first_bar.close == 102.0
    assert first_bar.volume == 15.0

