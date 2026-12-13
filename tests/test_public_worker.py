"""Run with Ubuntu's stdlib. Exercise the same dispatch as the shipped desktop worker."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

if sys.platform == "win32":
    raise unittest.SkipTest("The WSL adapter runs on Linux")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy/homelab/control"))
import host  # noqa: E402


class PublicWorker(unittest.TestCase):
    def test_registration_failure_reaches_desktop(self):
        def command(*args, **kwargs):
            if args[:2] == ("systemctl", "is-active"):
                raise RuntimeError("failed")
            if args[0] == "journalctl":
                return "Dev connector exited 1 during registration (status 429)."
            return ""

        with patch.object(host, "run", command), patch.object(host, "unit") as unit, patch.object(
            host, "overview", return_value={"public": "closed", "url": None}
        ), patch.object(host.time, "sleep"), self.assertRaisesRegex(RuntimeError, "429"):
            host.main("public")
        unit.assert_called_once_with("totet-homelab-public")


if __name__ == "__main__":
    unittest.main()
