from datetime import date
from services.market_session_calendar import MarketSessionCalendar


def test_specific_override_precedes_fallback(tmp_path):
    path = tmp_path / 'calendar.csv'
    path.write_text('date,market,is_open\n2025-01-01,ALL,0\n2025-01-01,US,1\n', encoding='utf8')
    cal = MarketSessionCalendar(csv_path=str(path))
    day = date(2025, 1, 1)
    assert cal.resolve_rule(market='US', trade_date=day).is_open
    assert not cal.resolve_rule(market='KR', trade_date=day).is_open
    assert cal.resolve_rule(market='KR', trade_date=date(2025, 1, 2)) is None
