"""Помилки бізнес-правил. У HTTP-коди їх перетворює main.py."""


class DomainError(Exception):
    pass


class NotFoundError(DomainError):
    pass


class ForbiddenError(DomainError):
    pass


class ConflictError(DomainError):
    pass


class InvalidInputError(DomainError):
    pass
