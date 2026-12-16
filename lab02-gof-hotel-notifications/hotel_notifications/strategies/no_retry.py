from ..models import Booking
from .base import RetryStrategy, Sender


class NoRetryStrategy(RetryStrategy):
    def send(self, sender: Sender, booking: Booking) -> None:
        sender(booking)
