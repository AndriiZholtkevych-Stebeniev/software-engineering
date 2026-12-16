from collections.abc import Callable

from .observers.base import BookingObserver
from .observers.email import EmailObserver
from .observers.push import PushObserver
from .observers.sms import SmsObserver
from .strategies.exponential_backoff import ExponentialBackoffStrategy
from .strategies.fixed_delay import FixedDelayStrategy
from .strategies.no_retry import NoRetryStrategy


class SenderFactory:
    _creators: dict[str, Callable[[], BookingObserver]] = {
        "email": lambda: EmailObserver(ExponentialBackoffStrategy()),
        "sms": lambda: SmsObserver(NoRetryStrategy()),
        "push": lambda: PushObserver(FixedDelayStrategy()),
    }

    @classmethod
    def create(cls, channel: str) -> BookingObserver:
        if channel not in cls._creators:
            raise ValueError(f"Unknown channel: {channel}")
        return cls._creators[channel]()
