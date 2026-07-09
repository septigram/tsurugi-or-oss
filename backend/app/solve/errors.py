"""Solve pipeline exceptions."""


class SolveInputError(Exception):
    """Raised when session input is missing or obviously insufficient."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)
