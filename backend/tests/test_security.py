import hashlib
import hmac
import json
import unittest
from urllib.parse import urlencode
from unittest.mock import patch

from fastapi import HTTPException

from app.security import TelegramUser, validate_init_data

BOT_TOKEN = "test-token"


def make_init_data(auth_date: int) -> str:
    fields = {
        "auth_date": str(auth_date),
        "query_id": "AAEAAExample",
        "user": json.dumps({"id": 123456789, "first_name": "Test"}, separators=(",", ":")),
    }
    data_check_string = "\n".join(
        f"{key}={value}" for key, value in sorted(fields.items())
    )
    secret_key = hmac.new(
        b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256
    ).digest()
    fields["hash"] = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()
    return urlencode(fields)


class TelegramInitDataTests(unittest.TestCase):
    def setUp(self):
        self.settings_patch = patch("app.security.settings.bot_token", BOT_TOKEN)
        self.settings_patch.start()
        self.addCleanup(self.settings_patch.stop)

    def test_accepts_valid_signed_init_data(self):
        user = validate_init_data(make_init_data(1_700_000_000), now=1_700_000_001)
        self.assertEqual(user.telegram_id, 123456789)
        self.assertEqual(user.telegram_name, "Test")
        self.assertIsNone(user.username)

    def test_rejects_tampered_init_data(self):
        init_data = make_init_data(1_700_000_000).replace("123456789", "123456788")
        with self.assertRaises(HTTPException) as raised:
            validate_init_data(init_data, now=1_700_000_001)
        self.assertEqual(raised.exception.status_code, 401)

    def test_rejects_duplicate_fields(self):
        init_data = f"{make_init_data(1_700_000_000)}&auth_date=1700000000"
        with self.assertRaises(HTTPException) as raised:
            validate_init_data(init_data, now=1_700_000_001)
        self.assertEqual(raised.exception.status_code, 401)

    def test_rejects_expired_and_future_auth_dates(self):
        with self.assertRaises(HTTPException):
            validate_init_data(make_init_data(1_600_000_000), now=1_700_000_000)
        with self.assertRaises(HTTPException):
            validate_init_data(make_init_data(1_700_000_100), now=1_700_000_000)


if __name__ == "__main__":
    unittest.main()
