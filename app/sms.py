"""SMS sending behind one small interface. Demo mode never touches the network."""
import uuid

import httpx

from . import config


class SmsError(Exception):
    """Safe-to-show error. Never includes the phone number or message text."""


class MockSender:
    """Demo sender. Records nothing real and calls nothing external."""

    mode = "demo"

    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, to_e164: str, body: str) -> str:
        self.sent.append((to_e164, body))
        return "demo-" + uuid.uuid4().hex[:12]


class TelnyxSender:
    mode = "live"
    URL = "https://api.telnyx.com/v2/messages"

    def __init__(self, api_key: str, from_number: str, timeout: float = 20.0):
        self.api_key = api_key
        self.from_number = from_number
        self.timeout = timeout

    def send(self, to_e164: str, body: str) -> str:
        try:
            response = httpx.post(
                self.URL,
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"from": self.from_number, "to": to_e164, "text": body},
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise SmsError("Could not reach Telnyx (network error).") from exc
        if response.status_code >= 300:
            raise SmsError(f"Telnyx refused the text (HTTP {response.status_code}).")
        try:
            return str(response.json()["data"]["id"])
        except (KeyError, ValueError, TypeError) as exc:
            raise SmsError("Telnyx sent an unexpected reply.") from exc


def get_sender(live_requested: bool):
    """Live only when live mode is ON and both Telnyx values are present. Otherwise demo."""
    key, number = config.telnyx_api_key(), config.telnyx_from_number()
    if live_requested and key and number:
        return TelnyxSender(key, number)
    return MockSender()
