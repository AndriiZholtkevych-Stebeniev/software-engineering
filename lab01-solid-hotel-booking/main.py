from hotel_booking.discounts import StandardDiscount, VipDiscount
from hotel_booking.extensions.corporate_discount import CorporateDiscount
from hotel_booking.extensions.paypal_payment import PayPalPaymentProcessor
from hotel_booking.extensions.sms_notifier import SmsNotifier
from hotel_booking.models import Booking, Room
from hotel_booking.notifiers import EmailNotifier
from hotel_booking.payments import CreditCardPaymentProcessor, CryptoPaymentProcessor
from hotel_booking.repositories import MySQLBookingRepository
from hotel_booking.service import HotelBookingService


def build_base_service() -> HotelBookingService:
    return HotelBookingService(
        discounts={
            "VIP": VipDiscount(),
            "Standard": StandardDiscount(),
        },
        payment_processors={
            "CreditCard": CreditCardPaymentProcessor(),
            "Crypto": CryptoPaymentProcessor(),
        },
        repository=MySQLBookingRepository(),
        notifier=EmailNotifier(),
    )


def build_extended_service() -> HotelBookingService:
    return HotelBookingService(
        discounts={
            "VIP": VipDiscount(),
            "Standard": StandardDiscount(),
            "Corporate": CorporateDiscount(),
        },
        payment_processors={
            "CreditCard": CreditCardPaymentProcessor(),
            "Crypto": CryptoPaymentProcessor(),
            "PayPal": PayPalPaymentProcessor(),
        },
        repository=MySQLBookingRepository(),
        notifier=SmsNotifier(),
    )


def run(service: HotelBookingService, booking: Booking, payment_type: str) -> None:
    print(f"\nBooking {booking.id} ({booking.guest_type}, {payment_type})")
    total = service.process_booking(booking, payment_type)
    print(f"Total charged: {total:.2f}")


def main() -> None:
    print("=== Base configuration: Email notifications ===")
    base_service = build_base_service()
    run(
        base_service,
        Booking("B-001", "VIP", "olena@example.com", "+380501112233", 3, [Room("101", 1200.0)]),
        "CreditCard",
    )
    run(
        base_service,
        Booking("B-002", "Standard", "ivan@example.com", "+380671234567", 2, [Room("102", 900.0)]),
        "Crypto",
    )

    print("\n=== Extended configuration: Corporate + PayPal + SMS ===")
    extended_service = build_extended_service()
    run(
        extended_service,
        Booking(
            "B-003",
            "Corporate",
            "travel@company.com",
            "+380931112244",
            4,
            [Room("201", 1500.0), Room("202", 1500.0)],
        ),
        "PayPal",
    )


if __name__ == "__main__":
    main()
