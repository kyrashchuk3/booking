class BookingError(Exception):
    """Спільний предок усіх помилок бібліотеки."""


class InvalidBookingError(BookingError):
    pass


class BookingForbiddenError(BookingError):
    pass


class BookingNotFoundError(BookingError):
    pass


class BookingConflictError(BookingError):
    pass
