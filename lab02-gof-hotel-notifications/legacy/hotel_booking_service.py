class HotelBookingService:
    def place_booking(self, booking):
        print(f"Saving booking {booking.id}...")

        if booking.guest.wants_email:
            print(f"Sending EMAIL to {booking.guest.email}: booking confirmed")
        if booking.guest.wants_sms:
            print(f"Sending SMS to {booking.guest.phone}: booking confirmed")

        print(f"[ANALYTICS] booking {booking.id} placed, total={booking.total}")
