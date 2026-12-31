from app.data.intraday_backfill import normalize_kis_intraday_rows, aggregate_bars


def test_sort_deduplicate_then_group():
    bars = normalize_kis_intraday_rows(symbol="DEMO", trade_date="20250102", timezone_name="UTC", rows=[
        dict(hour="0901", close=102, volume=4), dict(hour="0900", close=50),
        dict(hour="0900", close=101, volume=5), dict(hour="xxxx", close=40)])
    assert len(bars) == 2
    result, = aggregate_bars(bars=bars, interval_sec=300)
    assert (result.open, result.close, result.volume) == (101, 102, 9)
