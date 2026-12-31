from app.data.tick_accumulator import TickAccumulator
from app.data.bar_builder import BarBuilder


def test_duplicate_snapshot_does_not_change_volume():
    acc = TickAccumulator()
    args = dict(symbol="DEMO", price=42, cumulative_volume=20, ts=10)
    assert acc.ingest(**args).volume_delta == 20
    assert acc.ingest(**args) is None


def test_boundary_and_symbol_isolation():
    acc, builder = TickAccumulator(), BarBuilder()
    for symbol, price, volume, ts in [("A", 10, 3, 1), ("B", 9, 4, 2), ("A", 12, 5, 59), ("A", 11, 6, 60)]:
        tick = acc.ingest(symbol=symbol, price=price, cumulative_volume=volume, ts=ts)
        closed = builder.ingest(tick)
    assert len(closed) == 1
    assert (closed[0].open, closed[0].close, closed[0].volume) == (10, 12, 5)
    assert builder.get_bars(symbol="A")[-1].volume == 1
    assert builder.get_bars(symbol="B")[0].volume == 4


def test_readers_cannot_mutate_internal_bars():
    builder = BarBuilder()
    builder.ingest(TickAccumulator().ingest(symbol="DEMO", price=10, cumulative_volume=3, ts=1))
    builder.get_bars(symbol="DEMO")[0].close = 999
    assert builder.get_bars(symbol="DEMO")[0].close == 10
