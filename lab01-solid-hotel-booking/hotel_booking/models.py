from dataclasses import dataclass, field


@dataclass(frozen=True)
class Room:
    number: str
    price_per_night: float


@dataclass
class Booking:
    id: str
    guest_type: str
    guest_email: str
    guest_phone: str
    nights: int
    rooms: list[Room] = field(default_factory=list)

    def subtotal(self) -> float:
        return sum(room.price_per_night for room in self.rooms) * self.nights
