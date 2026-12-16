from collections.abc import Mapping

from .interfaces import BookingRepository, DiscountStrategy, Notifier, PaymentProcessor
from .models import Booking


class HotelBookingService:
    CONFIRMATION_MESSAGE = "Your booking is confirmed."

    def __init__(
        self,
        discounts: Mapping[str, DiscountStrategy],
        payment_processors: Mapping[str, PaymentProcessor],
        repository: BookingRepository,
        notifier: Notifier,
    ) -> None:
        self._discounts = dict(discounts)
        self._payment_processors = dict(payment_processors)
        self._repository = repository
        self._notifier = notifier

    def process_booking(self, booking: Booking, payment_type: str) -> float:
        if not booking.rooms:
            raise ValueError("Booking is empty")

        total = self.calculate_total(booking)
        self._payment_processors[payment_type].pay(total)
        self._repository.save(booking)
        self._notifier.notify(booking, self.CONFIRMATION_MESSAGE)
        return total

    def calculate_total(self, booking: Booking) -> float:
        subtotal = booking.subtotal()
        strategy = self._discounts.get(booking.guest_type)
        if strategy is None:
            return subtotal
        return strategy.apply(subtotal)
