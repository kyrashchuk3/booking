"""Помилки застосунку. У HTTP-коди їх перетворює middleware.py."""


class AppError(Exception):
    pass


class InvalidInputError(AppError):
    pass


class UnauthorizedError(AppError):
    pass


class ForbiddenError(AppError):
    pass


class NotFoundError(AppError):
    pass


class ConflictError(AppError):
    pass


class StorageUnavailableError(AppError):
    """Джерело даних не відповіло. Запит можна безпечно повторити."""
