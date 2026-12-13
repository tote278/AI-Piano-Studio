"""Home Lab safety/desktop regressions. Never touch the live Windows startup value."""
import importlib.util
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

CONTROL = Path(__file__).resolve().parents[1] / "deploy/homelab/control"


def module(name):
    spec = importlib.util.spec_from_file_location(name, CONTROL / (name + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class QueueGuard(unittest.TestCase):
    def test_missing_registry_blocks(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(RuntimeError, "registry"):
            module("queue_check").check(Path(tmp))

    def test_all_owners_checked_and_terminal_jobs_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "accounts.sqlite3").touch()
            owner = root / "owners/second"
            owner.mkdir(parents=True)
            with closing(sqlite3.connect(owner / "studio.sqlite3")) as db:
                db.execute("CREATE TABLE ai_jobs(state TEXT)")
                db.execute("INSERT INTO ai_jobs VALUES('running')")
                db.commit()
                check = module("queue_check").check
                with self.assertRaisesRegex(RuntimeError, "AI queue busy"):
                    check(root)
                db.execute("UPDATE ai_jobs SET state='completed'")
                db.commit()
                check(root)

    def test_unreadable_queue_schema_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "accounts.sqlite3").touch()
            owner = root / "owners/first"
            owner.mkdir(parents=True)
            (owner / "studio.sqlite3").touch()
            with self.assertRaises(sqlite3.DatabaseError):
                module("queue_check").check(root)


@unittest.skipUnless(os.name == "nt", "Windows only")
class WindowsControl(unittest.TestCase):
    def test_autorun_roundtrip_in_isolated_registry_key(self):
        import uuid
        import winreg
        host = module("windows_host")
        key = "Software\\TOTET\\test-" + uuid.uuid4().hex
        try:
            with patch.object(host, "RUN_KEY", key), patch.object(sys, "frozen", True, create=True):
                self.assertFalse(host.autorun())
                host.set_autorun(True)
                self.assertTrue(host.autorun())
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                    self.assertEqual(winreg.QueryValueEx(handle, host.VALUE)[0], f'"{sys.executable}" --login')
                host.set_autorun(False)
                self.assertFalse(host.autorun())
        finally:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)

    def test_url_requires_exact_origin(self):
        parser = module("windows_host").PUBLIC
        self.assertTrue(parser.fullmatch("https://demo-name.trycloudflare.com"))
        for url in ("http://demo-name.trycloudflare.com", "https://localhost", "https://demo.trycloudflare.com.evil",
                    "https://demo.trycloudflare.com@localhost", "https://demo.trycloudflare.com/path"):
            self.assertFalse(parser.fullmatch(url))
