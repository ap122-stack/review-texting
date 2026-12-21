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


class AwsSender:
    """AWS End User Messaging SMS. One attempt only, so a slow reply never sends a text twice."""

    mode = "live"

    def __init__(self, region: str, from_number: str, key_id: str, secret: str, timeout: float = 20.0):
        self.region = region
        self.from_number = from_number
        self.key_id = key_id
        self.secret = secret
        self.timeout = timeout

    def _client(self):
        import boto3  # loaded only for live AWS sending
        from botocore.config import Config

        return boto3.client(
            "pinpoint-sms-voice-v2",
            region_name=self.region,
            aws_access_key_id=self.key_id,
            aws_secret_access_key=self.secret,
            config=Config(connect_timeout=self.timeout, read_timeout=self.timeout,
                          retries={"total_max_attempts": 1}),
        )

    def send(self, to_e164: str, body: str) -> str:
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            response = self._client().send_text_message(
                DestinationPhoneNumber=to_e164,
                OriginationIdentity=self.from_number,
                MessageBody=body,
                MessageType="TRANSACTIONAL",
            )
        except ClientError as exc:
            # Only the error code: AWS error messages can repeat the phone number.
            code = exc.response.get("Error", {}).get("Code", "unknown error")
            raise SmsError(f"AWS refused the text ({code}).") from exc
        except BotoCoreError as exc:
            raise SmsError("Could not reach AWS (network or setup error).") from exc
        try:
            return str(response["MessageId"])
        except (KeyError, TypeError) as exc:
            raise SmsError("AWS sent an unexpected reply.") from exc


def provider_status() -> dict:
    """What Settings shows, and whether LIVE is possible. Never returns a whole key."""
    provider = config.sms_provider()
    if provider == "telnyx":
        name, key, number = "Telnyx", config.telnyx_api_key(), config.telnyx_from_number()
        ready = bool(key and number)
    elif provider == "aws":
        name, key, number = "AWS", config.aws_access_key_id(), config.aws_sms_from()
        ready = bool(key and number and config.aws_secret_access_key() and config.aws_region())
    else:
        name, key, number, ready = "Unknown provider (check SMS_PROVIDER)", "", "", False
    return {
        "name": name,
        "ready": ready,
        "key_set": bool(key),
        "key_tail": key[-4:] if len(key) >= 8 else "",
        "number_set": bool(number),
    }


def get_sender(live_requested: bool):
    """Live only when live mode is ON and the chosen provider is fully set up. Otherwise demo."""
    if not (live_requested and provider_status()["ready"]):
        return MockSender()
    if config.sms_provider() == "aws":
        return AwsSender(config.aws_region(), config.aws_sms_from(),
                         config.aws_access_key_id(), config.aws_secret_access_key())
    return TelnyxSender(config.telnyx_api_key(), config.telnyx_from_number())
