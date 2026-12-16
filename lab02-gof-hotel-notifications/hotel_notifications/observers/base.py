from abc import ABC, abstractmethod

from ..models import Booking


class BookingObserver(ABC):
    @abstractmethod
    def notify(self, booking: Booking) -> None:
        ...
