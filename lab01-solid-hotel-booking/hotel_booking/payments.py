from .interfaces import PaymentProcessor


class CreditCardPaymentProcessor(PaymentProcessor):
    def pay(self, amount: float) -> None:
        print(f"Processing credit card payment for {amount:.2f}")


class CryptoPaymentProcessor(PaymentProcessor):
    def pay(self, amount: float) -> None:
        print(f"Processing crypto payment for {amount:.2f}")
