"""Constants for atoll_streamer."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "atoll_streamer"
ATTRIBUTION = "Data provided by the ATOLL streamer's local API"
MANUFACTURER = "ATOLL"

DEFAULT_PORT = 80
