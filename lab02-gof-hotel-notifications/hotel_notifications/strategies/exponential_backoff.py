import time

from ..models import Booking
from .base import RetryStrategy, Sender


class ExponentialBackoffStrategy(RetryStrategy):
    def __init__(self, max_attempts: int = 3, base_delay: float = 1.0) -> None:
        self._max_attempts = max_attempts
        self._base_delay = base_delay

    def send(self, sender: Sender, booking: Booking) -> None:
        for attempt in range(self._max_attempts):
            try:
                sender(booking)
                return
            except ConnectionError:
                if attempt == self._max_attempts - 1:
                    raise
                time.sleep(self._base_delay * 2 ** attempt)
