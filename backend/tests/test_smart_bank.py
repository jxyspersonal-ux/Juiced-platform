import sys, unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smart_bank import issue_grant, decide_output

class SmartBankPolicyTests(unittest.TestCase):
    def setUp(self):
        self.key = b"J" * 32
        self.now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
        self.grant = issue_grant(self.key, "BANK-001", "RENTAL-001", (self.now + timedelta(minutes=30)).isoformat())
    def test_valid_grant_enables_only_before_expiry(self):
        d = decide_output(self.grant, self.key, "BANK-001", self.now)
        self.assertTrue(d.enabled)
        self.assertEqual(d.reason, "authorized_until_expiry")
    def test_expired_grant_fails_closed(self):
        d = decide_output(self.grant, self.key, "BANK-001", self.now + timedelta(minutes=30))
        self.assertFalse(d.enabled); self.assertEqual(d.reason, "rental_expired")
    def test_tampering_fails_closed(self):
        altered = {"payload":dict(self.grant["payload"]), "signature":self.grant["signature"]}
        altered["payload"]["expires_at"] = (self.now + timedelta(days=2)).isoformat()
        self.assertFalse(decide_output(altered, self.key, "BANK-001", self.now).enabled)
    def test_grant_cannot_be_used_on_another_bank(self):
        self.assertEqual(decide_output(self.grant, self.key, "BANK-002", self.now).reason, "wrong_bank")
    def test_offline_or_untrusted_clock_fails_closed(self):
        self.assertEqual(decide_output(None, self.key, "BANK-001", self.now).reason, "missing_authorization")
        self.assertEqual(decide_output(self.grant, self.key, "BANK-001", self.now, False).reason, "untrusted_clock")
    def test_weak_key_rejected(self):
        with self.assertRaises(ValueError): issue_grant(b"weak", "BANK", "RENTAL", self.now.isoformat())

if __name__ == "__main__": unittest.main()
