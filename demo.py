from app.data.tick_accumulator import TickAccumulator
from app.data.bar_builder import BarBuilder


def main():
    acc, bars = TickAccumulator(), BarBuilder(interval_sec=60)
    for ts, price, total in [(1, 100, 10), (30, 102, 15), (61, 101, 20)]:
        tick = acc.ingest(symbol="DEMO", ts=ts, price=price, cumulative_volume=total)
        if tick:
            for bar in bars.ingest(tick):
                print(bar)


if __name__ == "__main__":
    main()
