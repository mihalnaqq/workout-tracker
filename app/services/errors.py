"""Ошибки предметной области, независимые от HTTP."""


class NotFoundError(Exception):
    pass


class InvalidInputError(Exception):
    pass
