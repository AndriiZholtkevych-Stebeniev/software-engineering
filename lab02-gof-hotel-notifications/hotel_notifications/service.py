from .models import Booking
from .observers.base import BookingObserver


class HotelBookingService:
    def __init__(self) -> None:
        self._observers: list[BookingObserver] = []

    def subscribe(self, observer: BookingObserver) -> None:
        self._observers.append(observer)

    def place_booking(self, booking: Booking) -> None:
        print(f"Saving booking {booking.id}...")
        self._notify(booking)

    def _notify(self, booking: Booking) -> None:
        for observer in self._observers:
            observer.notify(booking)
