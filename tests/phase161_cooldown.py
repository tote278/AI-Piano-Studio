"""Test desktop and tray entry points with a simulated failed connector; never start a tunnel."""

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6 import QtCore, QtGui, QtWidgets

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy/homelab/control"))
import center  # noqa: E402

if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QtWidgets.QApplication([])
    timestamp = center.datetime(2026, 1, 2, 3, 4, 5).timestamp()
    assert center.date(timestamp) == "02/01/2026, 03:04:05"
    assert center.date(None) == "Chưa rõ"
    with tempfile.TemporaryDirectory() as folder:
        settings = QtCore.QSettings(str(Path(folder) / "isolated.ini"), QtCore.QSettings.IniFormat)
        with (
            patch.object(center.C, "QSettings", return_value=settings),
            patch.object(center.C.QTimer, "singleShot"),
            patch.object(center.time, "time", return_value=1000) as now,
        ):
            window = center.Window(QtGui.QIcon())
            window.worker = Mock(action="public", error="Cloudflare HTTP 429")
            window.finished()
            assert not window.public_btn.isEnabled() and "120" in window.public_btn.text()
            assert settings.value("publicRetryAt", 0, type=int) == 1120
            with (
                patch.object(window, "confirm", return_value=True) as confirm,
                patch.object(window, "submit") as submit,
            ):
                window.public_click()
                confirm.assert_not_called()
                now.return_value = 1121
                window.public_controls()
                assert window.public_btn.isEnabled()
                window.public_click()
                submit.assert_called_once_with("public")
                window.worker = Mock()
                window.public_click()
                submit.assert_called_once_with("public")
            window.tray.hide()
    print("PASS: 429 delay, persistent deadline, re-enabled retry, second click while busy ignored.")
