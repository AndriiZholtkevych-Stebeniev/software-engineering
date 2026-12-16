from adapters.notifications.email_observer import EmailObserver
from adapters.notifications.retry_strategies import ExponentialBackoffStrategy, NoRetryStrategy
from adapters.notifications.sms_observer import SmsObserver
from adapters.persistence.sql_hotel_booking_repository import SqlHotelBookingRepository
from application.book_room import BookRoomUseCase
from domain.booking import Booking

DSN = "postgresql://localhost:5432/hotel"

def main() -> None:
    repo = SqlHotelBookingRepository(DSN)
    notifiers = [
        EmailObserver(ExponentialBackoffStrategy()),
        SmsObserver(NoRetryStrategy()),
    ]
    use_case = BookRoomUseCase(repo, notifiers)
    booking = Booking("B-001", "G-17", "olena@example.com", "+380501112233", "101", 3600.0)
    use_case.execute(booking)
    print(f"Booking {booking.id} saved")

if __name__ == "__main__":
    main()
