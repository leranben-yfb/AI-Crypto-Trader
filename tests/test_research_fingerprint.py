"""Model-source fingerprint must track changes but ignore Windows CRLF."""
import tempfile
import unittest
from pathlib import Path

from research_fingerprint import SOURCE_FILES, research_source_fingerprint


class ResearchFingerprintTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for name in SOURCE_FILES:
            (self.root / name).write_bytes(b"def evaluate():\n    return False\n")

    def tearDown(self):
        self.temp.cleanup()

    def test_identical_sources_have_identical_fingerprint(self):
        first = research_source_fingerprint(self.root)
        self.assertEqual(first, research_source_fingerprint(self.root))
        self.assertEqual(len(first), 64)

    def test_strategy_source_change_creates_new_research_era(self):
        original = research_source_fingerprint(self.root)
        (self.root / "research_signals.py").write_text("def evaluate():\n    return True\n")
        self.assertNotEqual(research_source_fingerprint(self.root), original)

    def test_market_metric_or_risk_code_change_is_detected(self):
        baseline = research_source_fingerprint(self.root)
        (self.root / "crypto_risk.py").write_text("risk = 2\n")
        self.assertNotEqual(research_source_fingerprint(self.root), baseline)

    def test_windows_crlf_normalization(self):
        original = research_source_fingerprint(self.root)
        for name in SOURCE_FILES:
            path = self.root / name
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(research_source_fingerprint(self.root), original)

    def test_missing_source_fails_instead_of_inventing_hash(self):
        (self.root / "crypto_market.py").unlink()
        with self.assertRaises(FileNotFoundError):
            research_source_fingerprint(self.root)


if __name__ == "__main__":
    unittest.main()
