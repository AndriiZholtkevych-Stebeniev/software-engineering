from adapters.notifications.retry_strategies import RetryStrategy
from application.ports import NotificationPort
from domain.booking import Booking

class EmailObserver(NotificationPort):
    def __init__(self, retry_strategy: RetryStrategy) -> None:
        self._retry_strategy = retry_strategy

    def notify(self, booking: Booking) -> None:
        self._retry_strategy.send(self._send, booking)

    def _send(self, booking: Booking) -> None:
        print(f"Sending EMAIL to {booking.guest_email}: booking {booking.id} confirmed")
