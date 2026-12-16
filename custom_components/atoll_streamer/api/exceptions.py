"""Exceptions raised by aioatoll."""


class AtollError(Exception):
    """Base class for all aioatoll errors."""


class AtollConnectionError(AtollError):
    """The device could not be reached (DNS, network, timeout, bare HTTP error)."""


class AtollApiError(AtollError):
    """The device answered with an error object."""

    def __init__(self, message: str, name: str | None = None) -> None:
        """Store the device error name and message."""
        super().__init__(message)
        self.name = name


class AtollUnsafeOperationError(AtollError):
    """A call was refused because it targets a destructive node (logout, reset...)."""
