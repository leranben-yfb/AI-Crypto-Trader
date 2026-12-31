"""Static safety checks for the optional Windows one-command launcher."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LocalValidationLauncherTests(unittest.TestCase):
    def test_shortcut_targets_checked_in_script(self):
        batch = (ROOT / "ELMS-Check.cmd").read_text(encoding="utf-8")
        self.assertIn("scripts\\validate_research.ps1", batch)
        self.assertIn("NoProfile", batch)

    def test_script_does_not_reset_or_change_branches(self):
        script = (ROOT / "scripts" / "validate_research.ps1").read_text(encoding="utf-8")
        self.assertIn('"--ff-only"', script)
        self.assertNotIn("git reset", script.lower())
        self.assertNotIn("git checkout", script.lower())
        self.assertNotIn("git clean", script.lower())

    def test_windows_git_stderr_is_logged_without_false_failure(self):
        script = (ROOT / "scripts" / "validate_research.ps1").read_text(encoding="utf-8")
        self.assertIn('$priorErrorAction = $ErrorActionPreference', script)
        self.assertIn('$ErrorActionPreference = "Continue"', script)
        self.assertIn('$ErrorActionPreference = $priorErrorAction', script)
        self.assertIn('$code = $LASTEXITCODE', script)
        self.assertIn('if ($code -ne 0)', script)
        self.assertIn('2>&1', script)

    def test_uses_read_only_existing_commands_and_bounded_cycles(self):
        script = (ROOT / "scripts" / "validate_research.ps1").read_text(encoding="utf-8")
        for required in ("unittest", "run_research_session.py",
                         "run_paper_health.py", "--max-cycles", "validation_latest.txt"):
            self.assertIn(required, script)
        for forbidden in ("place_order", "create_order", "submit_order",
                          "cancel_order", "api_private_key"):
            self.assertNotIn(forbidden, script.lower())

    def test_monitor_launcher_is_supervised_and_read_only(self):
        script = (ROOT / "ELMS-Monitor.cmd").read_text(encoding="utf-8")
        self.assertIn("run_research_session.py", script)
        self.assertIn("--interval-seconds 300", script)
        self.assertIn("read-only", script.lower())
        self.assertNotIn("--max-cycles", script)
        self.assertNotIn("create_order", script)
        self.assertNotIn("git push", script.lower())

    def test_does_not_upload_secret_or_account_data(self):
        script = (ROOT / "scripts" / "validate_research.ps1").read_text(encoding="utf-8")
        self.assertNotIn("git push", script.lower())
        self.assertNotIn("Invoke-RestMethod", script)
        self.assertNotIn("Invoke-WebRequest", script)


if __name__ == "__main__":
    unittest.main()
