from ..models import Booking
from .base import BookingObserver


class AnalyticsObserver(BookingObserver):
    def notify(self, booking: Booking) -> None:
        print(f"[ANALYTICS] booking {booking.id} placed, total={booking.total:.2f}")
