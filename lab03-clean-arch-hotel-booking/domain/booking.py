"""Domain layer: no external dependencies, under any circumstances.

This module must never import psycopg2, flask, requests or any other technical library.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Booking:
    id: str
    guest_id: str
    guest_email: str
    guest_phone: str
    room: str
    total: float

    @property
    def is_valid(self) -> bool:
        return self.total > 0
