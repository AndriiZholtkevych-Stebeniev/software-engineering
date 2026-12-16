from application.ports import OrderRepositoryPort
from domain.booking import Booking

class InMemoryHotelBookingRepository(OrderRepositoryPort):
    def __init__(self) -> None:
        self.saved: list[Booking] = []

    def save(self, booking: Booking) -> None:
        self.saved.append(booking)
