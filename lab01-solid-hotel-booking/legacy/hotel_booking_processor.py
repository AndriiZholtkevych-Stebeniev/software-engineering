class HotelBookingProcessor:
    def process_booking(self, booking, payment_type):
        if len(booking.rooms) == 0:
            raise Exception("Booking is empty")

        discount = 0
        if booking.guest_type == "VIP":
            discount = 0.2
        elif booking.guest_type == "Standard":
            discount = 0.05

        total = sum(room.price_per_night * booking.nights for room in booking.rooms) * (1 - discount)

        if payment_type == "CreditCard":
            print(f"Processing credit card payment for {total}")
        elif payment_type == "Crypto":
            print(f"Processing crypto payment for {total}")

        print(f"Saving booking {booking.id} to MySQL Database...")

        print(f"Sending Email to {booking.guest_email}: Your booking is confirmed.")
