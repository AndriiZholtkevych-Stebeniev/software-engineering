import pytest
from hypothesis import given, strategies as st
from loyalty_discount.calculator import LoyaltyDiscountCalculator

def test_discount_below_threshold():
    calc = LoyaltyDiscountCalculator()
    assert calc.calculate(200) == 0

def test_discount_above_threshold():
    calc = LoyaltyDiscountCalculator()
    assert calc.calculate(2000) == 200

def test_discount_at_threshold_is_applied():
    calc = LoyaltyDiscountCalculator()
    assert calc.calculate(1000) == 100

@given(booking_total=st.floats(min_value=1000, max_value=100_000, allow_nan=False, allow_infinity=False))
def test_discount_is_ten_percent_from_threshold(booking_total):
    """Інваріант: для будь-якої суми бронювання booking_total >= 1000 знижка завжди рівно 10% від суми."""
    calc = LoyaltyDiscountCalculator()
    assert calc.calculate(booking_total) == pytest.approx(booking_total * 0.10)
