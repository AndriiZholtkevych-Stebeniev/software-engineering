from .interfaces import DiscountStrategy


class PercentageDiscount(DiscountStrategy):
    rate: float = 0.0

    def apply(self, amount: float) -> float:
        return round(amount * (1 - self.rate), 2)


class StandardDiscount(PercentageDiscount):
    rate = 0.05


class VipDiscount(PercentageDiscount):
    rate = 0.2
