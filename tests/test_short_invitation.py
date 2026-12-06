import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository


class ShortInvitationTest(unittest.TestCase):
    def test_expired_code_cannot_create_a_session(self):
        with tempfile.TemporaryDirectory() as folder:
            repository = Repository(Path(folder) / 'synthetic.db')
            repository.init_schema()
            access = FamilyAccess(repository)
            now = datetime(2026, 1, 1, tzinfo=timezone.utc)
            with patch('chromantis.db.family_access.datetime') as clock:
                clock.now.return_value = now
                _, expired = access.invite('Synthetic', expires_in_seconds=60)
                _, valid = access.invite('Synthetic second', expires_in_seconds=600)
                clock.now.return_value = now + timedelta(seconds=60)
                self.assertIsNone(access.redeem(expired))
                session = access.redeem(valid)
                self.assertIsNotNone(session)
                self.assertIsNone(access.redeem(valid))
                self.assertIsNotNone(access.resolve(session))
