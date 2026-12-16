"""Config flow for atoll_streamer — user setup, SSDP discovery and reconfigure."""

from typing import Any
from urllib.parse import urlparse

from custom_components.atoll_streamer.api import AtollClient, AtollConnectionError, AtollError, DeviceInfo
from custom_components.atoll_streamer.const import DEFAULT_PORT, DOMAIN, LOGGER
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.ssdp import ATTR_UPNP_SERIAL, SsdpServiceInfo
from homeassistant.loader import async_get_loaded_integration

from .schemas import get_connection_schema


class AtollStreamerConfigFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the config flow for atoll_streamer."""

    VERSION = 1

    _discovered: dict[str, Any]
    _device_info: DeviceInfo | None = None

    async def _async_read_device(self, host: str, port: int) -> tuple[DeviceInfo | None, str | None]:
        """
        Connect to the device and read who it is.

        Returns:
            The device information and no error, or no information and the error key to show.

        """
        client = AtollClient(host, port, session=async_get_clientsession(self.hass))
        try:
            info = await client.get_device_info()
        except AtollConnectionError as err:
            LOGGER.debug("Failed to connect to %s:%s: %s", host, port, err)
            return None, "cannot_connect"
        except AtollError as err:
            LOGGER.debug("Unexpected API error from %s:%s: %s", host, port, err)
            return None, "unknown"
        if not info.serial_number:
            return None, "unknown"
        return info, None

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """
        Handle a flow started by the user.

        Returns:
            The form, or the created config entry.

        """
        errors: dict[str, str] = {}

        if user_input is not None:
            data = {
                CONF_HOST: user_input[CONF_HOST].strip(),
                CONF_PORT: int(user_input[CONF_PORT]),
            }
            info, error = await self._async_read_device(data[CONF_HOST], data[CONF_PORT])
            if info is not None:
                await self.async_set_unique_id(info.serial_number, raise_on_progress=False)
                self._abort_if_unique_id_configured(updates=data)
                return self.async_create_entry(title=info.name or info.model, data=data)
            errors["base"] = error or "unknown"

        integration = async_get_loaded_integration(self.hass, DOMAIN)

        return self.async_show_form(
            step_id="user",
            data_schema=get_connection_schema(user_input),
            errors=errors,
            description_placeholders={
                "documentation_url": integration.documentation or "",
            },
        )

    async def async_step_ssdp(self, discovery_info: SsdpServiceInfo) -> config_entries.ConfigFlowResult:
        """
        Handle a streamer announced over SSDP.

        Returns:
            The confirmation form, or an abort when the device is known or unreachable.

        """
        host = urlparse(discovery_info.ssdp_location or "").hostname
        serial = discovery_info.upnp.get(ATTR_UPNP_SERIAL)
        if not host or not serial:
            return self.async_abort(reason="cannot_connect")

        await self.async_set_unique_id(serial)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})

        info, error = await self._async_read_device(host, DEFAULT_PORT)
        if info is None:
            return self.async_abort(reason=error or "unknown")

        self._discovered = {CONF_HOST: host, CONF_PORT: DEFAULT_PORT}
        self._device_info = info
        self.context["title_placeholders"] = {"name": info.name or info.model}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """
        Ask the user to confirm the discovered streamer.

        Returns:
            The form, or the created config entry.

        """
        info = self._device_info
        if info is None:
            return self.async_abort(reason="unknown")
        if user_input is not None:
            return self.async_create_entry(title=info.name or info.model, data=self._discovered)

        self._set_confirm_only()
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={
                "name": info.name or info.model,
                "host": self._discovered[CONF_HOST],
            },
        )

    async def async_step_reconfigure(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """
        Handle reconfiguration of an existing entry.

        Returns:
            The form, or the abort that follows the entry update.

        """
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            data = {
                CONF_HOST: user_input[CONF_HOST].strip(),
                CONF_PORT: int(user_input[CONF_PORT]),
            }
            info, error = await self._async_read_device(data[CONF_HOST], data[CONF_PORT])
            if info is not None:
                await self.async_set_unique_id(info.serial_number)
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(entry, data_updates=data)
            errors["base"] = error or "unknown"

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(get_connection_schema(), user_input or entry.data),
            errors=errors,
        )
