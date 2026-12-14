"""Config flow інтеграції Silpo: телефон -> OTP -> entry."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SilpoAuth, SilpoAuthError, SilpoError, SilpoNotRegistered
from .const import (
    CONF_REAUTH_NOTIFY,
    CONF_SCAN_INTERVAL,
    DEFAULT_REAUTH_NOTIFY,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class SilpoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Двокроковий OTP-флоу."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "SilpoOptionsFlow":
        return SilpoOptionsFlow()

    def __init__(self) -> None:
        self._auth: SilpoAuth | None = None
        self._phone: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Крок 1: ввід телефону, надсилання SMS."""
        errors: dict[str, str] = {}
        if user_input is not None:
            session = async_get_clientsession(self.hass)
            self._auth = SilpoAuth(session)
            self._phone = user_input["phone"]
            try:
                await self._auth.async_request_otp(self._phone)
            except ValueError:
                errors["base"] = "invalid_phone"
            except SilpoNotRegistered:
                errors["base"] = "not_registered"
            except SilpoError:
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_otp()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required("phone"): str}),
            errors=errors,
        )

    async def async_step_otp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Крок 2: ввід коду з SMS, отримання токенів."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                tokens = await self._auth.async_verify_otp(user_input["code"])
            except ValueError:
                errors["base"] = "invalid_code"
            except SilpoAuthError:
                errors["base"] = "invalid_auth"
            else:
                return self.async_create_entry(
                    title=f"Silpo {self._phone}",
                    data={
                        "phone": self._phone,
                        "access_token": tokens["access_token"],
                        "refresh_token": tokens.get("refresh_token"),
                        "expires_in": tokens.get("expires_in"),
                    },
                )

        return self.async_show_form(
            step_id="otp",
            data_schema=vol.Schema({vol.Required("code"): str}),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Повторна авторизація: refresh_token протух, потрібен новий OTP."""
        self._phone = entry_data.get("phone")
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm re-auth; the SMS is sent ONLY after the user submits.

        HA starts the reauth flow automatically (on every restart / failed
        setup), so sending the SMS on the first form render would spam the user.
        """
        errors: dict[str, str] = {}
        if user_input is not None:
            if self._auth is None:
                self._auth = SilpoAuth(async_get_clientsession(self.hass))
            try:
                await self._auth.async_request_otp(self._phone)
            except SilpoNotRegistered:
                errors["base"] = "not_registered"
            except (ValueError, SilpoError):
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_reauth_otp()

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({}),
            description_placeholders={"phone": self._phone or ""},
            errors=errors,
        )

    async def async_step_reauth_otp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter the SMS code during re-authentication."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                tokens = await self._auth.async_verify_otp(user_input["code"])
            except ValueError:
                errors["base"] = "invalid_code"
            except SilpoAuthError:
                errors["base"] = "invalid_auth"
            else:
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(),
                    data_updates={
                        "access_token": tokens["access_token"],
                        "refresh_token": tokens.get("refresh_token"),
                        "expires_in": tokens.get("expires_in"),
                    },
                )

        return self.async_show_form(
            step_id="reauth_otp",
            data_schema=vol.Schema({vol.Required("code"): str}),
            description_placeholders={"phone": self._phone or ""},
            errors=errors,
        )


class SilpoOptionsFlow(OptionsFlow):
    """Параметри інтеграції: інтервал опитування, сповіщення про повторний вхід."""

    async def async_step_init(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        opts = self.config_entry.options
        schema = vol.Schema({
            vol.Optional(
                CONF_REAUTH_NOTIFY,
                default=opts.get(CONF_REAUTH_NOTIFY, DEFAULT_REAUTH_NOTIFY),
            ): bool,
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): int,
        })
        return self.async_show_form(step_id="init", data_schema=schema)
