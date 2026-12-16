from ..interfaces import Notifier
from ..models import Booking


class SmsNotifier(Notifier):
    def notify(self, booking: Booking, message: str) -> None:
        print(f"Sending SMS to {booking.guest_phone}: {message}")
