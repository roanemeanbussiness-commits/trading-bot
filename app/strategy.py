from dataclasses import dataclass


@dataclass(frozen=True)
class StrategyDecision:
    signal: str
    reason: str


class MeanReversionStrategy:
    def __init__(self, buy_deviation_bps: float, sell_deviation_bps: float) -> None:
        self.buy_deviation = buy_deviation_bps / 10_000
        self.sell_deviation = sell_deviation_bps / 10_000

    def decide(self, prices: list[float], has_position: bool) -> StrategyDecision:
        if len(prices) < 3:
            return StrategyDecision("hold", "warming up")

        current = prices[-1]
        average = sum(prices) / len(prices)
        deviation = (current - average) / average

        if not has_position and deviation <= -self.buy_deviation:
            return StrategyDecision("buy", f"price {abs(deviation):.2%} below lookback average")
        if has_position and deviation >= self.sell_deviation:
            return StrategyDecision("sell", f"price {deviation:.2%} above lookback average")
        return StrategyDecision("hold", "inside strategy band")
