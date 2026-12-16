from hotel_notifications.models import Booking, Guest
from hotel_notifications.observers.analytics import AnalyticsObserver
from hotel_notifications.sender_factory import SenderFactory
from hotel_notifications.service import HotelBookingService


def main() -> None:
    booking_service = HotelBookingService()
    for channel in ("email", "sms", "push"):
        booking_service.subscribe(SenderFactory.create(channel))
    booking_service.subscribe(AnalyticsObserver())

    guest = Guest("Olena Kovalenko", "olena@example.com", "+380501112233")
    booking_service.place_booking(Booking("B-001", guest, "101", 3600.0))


if __name__ == "__main__":
    main()
