from .interfaces import Notifier
from .models import Booking


class EmailNotifier(Notifier):
    def notify(self, booking: Booking, message: str) -> None:
        print(f"Sending Email to {booking.guest_email}: {message}")
