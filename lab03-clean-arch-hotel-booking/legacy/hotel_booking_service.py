class HotelBookingService:
    def __init__(self, db_connection):
        self.db = db_connection

    def place_booking(self, booking):
        if booking.total <= 0:
            raise ValueError("Booking total must be positive")
        cursor = self.db.cursor()
        cursor.execute(
            "INSERT INTO bookings (id, guest_id, room, total) VALUES (%s, %s, %s, %s)",
            (booking.id, booking.guest_id, booking.room, booking.total),
        )
        self.db.commit()
        EmailObserver(ExponentialBackoffStrategy()).notify(booking)
        SmsObserver(NoRetryStrategy()).notify(booking)
