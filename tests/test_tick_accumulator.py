from __future__ import annotations

from app.data.tick_accumulator import TickAccumulator


def test_tick_accumulator_computes_volume_delta() -> None:
    acc = TickAccumulator()

    t1 = acc.ingest(symbol="DEMO01", price=70000, cumulative_volume=100, ts=1.0)
    t2 = acc.ingest(symbol="DEMO01", price=70100, cumulative_volume=130, ts=2.0)
    t3 = acc.ingest(symbol="DEMO01", price=69900, cumulative_volume=10, ts=3.0)

    assert t1 is not None and t1.volume_delta == 100
    assert t2 is not None and t2.volume_delta == 30
    assert t3 is not None and t3.volume_delta == 10

