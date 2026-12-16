from abc import ABC, abstractmethod
from domain.booking import Booking

class OrderRepositoryPort(ABC):
    @abstractmethod
    def save(self, booking: Booking) -> None:
        ...

class NotificationPort(ABC):
    @abstractmethod
    def notify(self, booking: Booking) -> None:
        ...
