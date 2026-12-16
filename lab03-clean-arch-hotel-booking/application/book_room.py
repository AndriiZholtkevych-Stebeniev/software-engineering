from application.ports import NotificationPort, OrderRepositoryPort
from domain.booking import Booking

class BookRoomUseCase:
    def __init__(self, repo: OrderRepositoryPort, notifiers: list[NotificationPort]) -> None:
        self._repo = repo
        self._notifiers = notifiers

    def execute(self, booking: Booking) -> None:
        if not booking.is_valid:
            raise ValueError(f"Booking {booking.id} has invalid total: {booking.total}")
        self._repo.save(booking)
        for notifier in self._notifiers:
            notifier.notify(booking)
