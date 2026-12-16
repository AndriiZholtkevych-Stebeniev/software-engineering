import psycopg2
from application.ports import OrderRepositoryPort
from domain.booking import Booking

class SqlHotelBookingRepository(OrderRepositoryPort):
    def __init__(self, dsn: str) -> None:
        self._connection = psycopg2.connect(dsn)

    def save(self, booking: Booking) -> None:
        with self._connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO bookings (id, guest_id, room, total) VALUES (%s, %s, %s, %s)",
                (booking.id, booking.guest_id, booking.room, booking.total),
            )
        self._connection.commit()
