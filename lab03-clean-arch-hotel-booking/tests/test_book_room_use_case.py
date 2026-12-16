import unittest
from adapters.persistence.in_memory_hotel_booking_repository import InMemoryHotelBookingRepository
from application.book_room import BookRoomUseCase
from application.ports import NotificationPort
from domain.booking import Booking

class FakeNotifier(NotificationPort):
    def __init__(self) -> None:
        self.notified: list[Booking] = []

    def notify(self, booking: Booking) -> None:
        self.notified.append(booking)

class BookRoomUseCaseTest(unittest.TestCase):
    def test_booking_is_saved_and_guest_notified_without_database(self):
        repo = InMemoryHotelBookingRepository()
        notifier = FakeNotifier()
        use_case = BookRoomUseCase(repo, [notifier])
        booking = Booking("B-001", "G-17", "olena@example.com", "+380501112233", "101", 3600.0)
        use_case.execute(booking)
        self.assertEqual(repo.saved, [booking])
        self.assertEqual(notifier.notified, [booking])

if __name__ == "__main__":
    unittest.main()
