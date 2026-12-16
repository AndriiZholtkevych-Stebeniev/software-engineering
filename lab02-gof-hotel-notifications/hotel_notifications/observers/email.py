from ..models import Booking
from ..strategies.base import RetryStrategy
from .base import BookingObserver


class EmailObserver(BookingObserver):
    def __init__(self, retry_strategy: RetryStrategy) -> None:
        self._retry_strategy = retry_strategy

    def notify(self, booking: Booking) -> None:
        if booking.guest.wants_email:
            self._retry_strategy.send(self._send, booking)

    def _send(self, booking: Booking) -> None:
        print(f"Sending EMAIL to {booking.guest.email}: booking {booking.id} confirmed")
