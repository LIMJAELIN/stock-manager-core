from dataclasses import dataclass


@dataclass(slots=True)
class TickEvent:
    symbol: str
    ts: float
    price: float
    cumulative_volume: float
    volume_delta: float

@dataclass(slots=True)
class Bar:
    symbol: str
    start_ts: float
    end_ts: float
    open: float
    high: float
    low: float
    close: float
    volume: float
