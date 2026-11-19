import unittest
from datetime import datetime, timezone

from jose import jwt

from app.core.config import settings
from app.core.security import ALGORITHM, create_access_token


class SecurityTests(unittest.TestCase):
    def test_access_token_uses_configured_twelve_hour_default(self):
        created_at = datetime.now(timezone.utc)
        token = create_access_token(42)
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"verify_exp": False},
        )
        expires_at = datetime.fromtimestamp(payload["exp"], timezone.utc)
        lifetime_minutes = (expires_at - created_at).total_seconds() / 60

        self.assertEqual(payload["sub"], "42")
        self.assertEqual(payload["ver"], 0)
        self.assertAlmostEqual(
            lifetime_minutes,
            settings.ACCESS_TOKEN_EXPIRE_MINUTES,
            delta=0.1,
        )


if __name__ == "__main__":
    unittest.main()
