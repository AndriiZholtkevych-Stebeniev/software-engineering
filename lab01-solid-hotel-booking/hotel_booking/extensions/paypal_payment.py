from ..interfaces import PaymentProcessor


class PayPalPaymentProcessor(PaymentProcessor):
    def pay(self, amount: float) -> None:
        print(f"Processing PayPal payment for {amount:.2f}")
