from dataclasses import dataclass


@dataclass(frozen=True)
class Guest:
    name: str
    email: str
    phone: str
    wants_email: bool = True
    wants_sms: bool = True


@dataclass(frozen=True)
class Booking:
    id: str
    guest: Guest
    room: str
    total: float
