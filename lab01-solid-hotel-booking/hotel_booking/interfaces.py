from abc import ABC, abstractmethod

from .models import Booking


class DiscountStrategy(ABC):
    @abstractmethod
    def apply(self, amount: float) -> float:
        ...


class PaymentProcessor(ABC):
    @abstractmethod
    def pay(self, amount: float) -> None:
        ...


class BookingRepository(ABC):
    @abstractmethod
    def save(self, booking: Booking) -> None:
        ...


class Notifier(ABC):
    @abstractmethod
    def notify(self, booking: Booking, message: str) -> None:
        ...
