"""Config flow schemas for the user and reconfigure steps."""

from collections.abc import Mapping
from typing import Any

import probatio

from custom_components.atoll_streamer.const import DEFAULT_PORT
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers import selector

_HOST_SELECTOR = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT))
_PORT_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(min=1, max=65535, mode=selector.NumberSelectorMode.BOX),
)


def get_connection_schema(defaults: Mapping[str, Any] | None = None) -> probatio.Schema:
    """
    Build the schema asking where the streamer is.

    Args:
        defaults: Previously submitted values, used to pre-fill the form.

    Returns:
        The probatio schema for the connection form.

    """
    defaults = defaults or {}
    return probatio.Schema(
        {
            probatio.Required(CONF_HOST, default=defaults.get(CONF_HOST, probatio.UNDEFINED)): _HOST_SELECTOR,
            probatio.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): _PORT_SELECTOR,
        },
    )


__all__ = ["get_connection_schema"]
