from abc import ABC, abstractmethod
from collections.abc import Callable

from ..models import Booking

Sender = Callable[[Booking], None]


class RetryStrategy(ABC):
    @abstractmethod
    def send(self, sender: Sender, booking: Booking) -> None:
        ...
