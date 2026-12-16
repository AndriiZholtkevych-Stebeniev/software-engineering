from .interfaces import BookingRepository
from .models import Booking


class MySQLBookingRepository(BookingRepository):
    def save(self, booking: Booking) -> None:
        print(f"Saving booking {booking.id} to MySQL Database...")
