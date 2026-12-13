"""TOTET Home Lab Control Center for the Windows notification area."""
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import qrcode
import windows_host as host
from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtNetwork as N
from PySide6 import QtWidgets as W

TITLE = "TOTET Home Lab Control Center"
PORTALS = {"Portainer": "https://localhost:9446", "Kuma": "http://127.0.0.1:3001/dashboard",
           "Piano Studio": "https://localhost:9448"}
NAMES = {"portainer": "Portainer", "piano": "Piano Docker", "kuma": "Uptime Kuma",
         "native": "Native Auth", "staging": "HTTPS Staging", "preview": "Private Preview"}
STATE = {"up": "Đang chạy", "down": "Lỗi", "standby": "Chờ", "closed": "Đã đóng", "stopped": "Đã dừng", "unknown": "Chưa rõ"}
GREEN, MUTED, WARN = "#72e0b9", "#9eafba", "#ffaf92"
STYLE = """
QWidget {background:#10171d;color:#e5ecf0;font:10pt 'Segoe UI';}
QFrame#rail {background:#101c21;border-right:1px solid #28383d;}
QFrame#rail QLabel, QFrame#card QLabel, QFrame#panel QLabel {background:transparent;}
QFrame#card,QFrame#panel {background:#19242c;border:1px solid #2c3a44;border-radius:12px;}
QLabel#title {font-size:22pt;font-weight:650;}
QLabel#brand {font-size:16pt;font-weight:700;color:#80e6c2;letter-spacing:2px;}
QLabel#section {font-size:13pt;font-weight:600;}
QLabel#value {font-size:18pt;font-weight:650;}
QLabel#minor {color:#a4b7c2;font-size:9pt;}
QPushButton,QToolButton,QComboBox {background:#22313b;color:#e1ecef;border:1px solid #374952;border-radius:7px;padding:7px 11px;}
QPushButton:hover,QToolButton:hover {background:#30454f;}
QPushButton:disabled {color:#7b8a92;background:#172027;border-color:#243039;}
QPushButton#start {background:#79e3b8;border:1px solid #91edc9;color:#102e27;font-weight:650;}
QPushButton#nav {background:transparent;text-align:left;border:0;padding:9px 12px;}
QPushButton#nav:checked {background:#204139;color:#91eac7;font-weight:600;}
QLabel#url {color:#89e7c4;}
QTableWidget,QPlainTextEdit {background:#18232b;alternate-background-color:#1b2931;border:0;selection-background-color:#285247;selection-color:#fff;}
QHeaderView::section {background:#19242c;color:#9eafba;border:0;border-bottom:1px solid #32424a;text-align:left;padding:5px;}
QScrollArea,QStackedWidget {border:0;}
QProgressBar {background:#263a40;border:0;height:3px;} QProgressBar::chunk {background:#73ddb5;}
QToolTip {background:#21313a;color:white;border:1px solid #536770;}
QCheckBox {spacing:9px;}
"""


def label(content, name=""):
    obj = W.QLabel(content)
    obj.setObjectName(name)
    return obj


def button(caption, callback, name=""):
    obj = W.QPushButton(caption)
    obj.setObjectName(name)
    obj.setCursor(C.Qt.PointingHandCursor)
    obj.clicked.connect(lambda _=False: callback())
    return obj


def block(name="panel"):
    widget = W.QFrame()
    widget.setObjectName(name)
    layout = W.QVBoxLayout(widget)
    layout.setContentsMargins(15, 11, 15, 11)
    layout.setSpacing(6)
    return widget, layout


def date(ts):
    return datetime.fromtimestamp(ts).strftime("%d/%m/%Y, %H:%M:%S") if ts else "Chưa rõ"


class Work(C.QThread):
    stage = C.Signal(str)

    def __init__(self, action, parent):
        super().__init__(parent)
        self.action = action
        self.result = None
        self.error = ""

    def run(self):
        try:
            self.result = host.execute(self.action, self.stage.emit)
        except Exception as exc:
            self.error = str(exc)


class Window(W.QMainWindow):
    def __init__(self, icon):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.setWindowIcon(icon)
        self.resize(1160, 775)
        self.setMinimumSize(730, 490)
        self.settings = C.QSettings("TOTET", "HomeLabControl")
        self.retry_at = self.settings.value("publicRetryAt", 0, type=int)
        self.retry_timer = C.QTimer(self)
        self.retry_timer.timeout.connect(self.public_controls)
        self.worker = None
        self.snapshot = {}
        self.exiting = False
        self.buttons = []
        self.intentional_stop = False
        self.navs = []
        central = W.QWidget()
        self.setCentralWidget(central)
        body = W.QHBoxLayout(central)
        body.setSpacing(0)
        body.setContentsMargins(0, 0, 0, 0)
        self.rail = W.QFrame()
        self.rail.setObjectName("rail")
        self.rail.setFixedWidth(184)
        side = W.QVBoxLayout(self.rail)
        side.setContentsMargins(14, 23, 14, 18)
        mark = label("")
        mark.setPixmap(icon.pixmap(40, 40))
        side.addWidget(mark)
        side.addWidget(label("TOTET", "brand"))
        side.addWidget(label("Home Lab Control Center", "minor"))
        side.addSpacing(24)
        self.pages = W.QStackedWidget()
        for i, caption in enumerate(("Tổng quan", "Nhật ký", "Sao lưu", "Cài đặt")):
            btn = button(caption, lambda i=i: self.page(i), "nav")
            btn.setCheckable(True)
            side.addWidget(btn)
            self.navs.append(btn)
        side.addStretch()
        side.addWidget(label("MỞ NHANH", "minor"))
        for name, url in PORTALS.items():
            side.addWidget(button("Mở " + name, lambda url=url: self.open_url(url), "nav"))
        body.addWidget(self.rail)
        right = W.QWidget()
        content = W.QVBoxLayout(right)
        content.setContentsMargins(22, 12, 22, 12)
        content.setSpacing(7)
        self.title = label("Tổng quan", "title")
        header = W.QHBoxLayout()
        header.addWidget(self.title)
        header.addStretch()
        self.refresh = button("↻   Kiểm tra", lambda: self.submit("status"))
        self.buttons.append(self.refresh)
        header.addWidget(self.refresh)
        content.addLayout(header)
        content.addWidget(self.pages, 1)
        self.status_line = label("Đang tải trạng thái…", "minor")
        self.status_line.setWordWrap(True)
        self.progress = W.QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(3)
        content.addWidget(self.progress)
        content.addWidget(self.status_line)
        body.addWidget(right, 1)
        self.dashboard()
        self.log_page()
        self.backup_page()
        self.settings_page()
        self.tray = W.QSystemTrayIcon(icon, self)
        self.tray.setToolTip(TITLE)
        menu = W.QMenu(self)
        for caption, fn in (("Mở Control Center", self.reveal), ("Khởi động hệ thống", lambda: self.submit("start")),
                            ("Mở website public", self.public_click), ("Sao chép URL public", self.copy),
                            ("Mở Portainer", lambda: self.open_url(PORTALS["Portainer"])),
                            ("Mở Kuma", lambda: self.open_url(PORTALS["Kuma"])),
                            ("Kiểm tra trạng thái", lambda: self.submit("status")),
                            ("Tắt máy chủ an toàn", self.shutdown), ("Thoát ứng dụng", self.quit_app)):
            menu.addAction(caption, fn)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.tray_click)
        self.tray.show()
        self.page(0)
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(lambda: self.submit("status") if not self.worker else None)
        self.timer.start(60000)
        self.public_controls()
        C.QTimer.singleShot(0, lambda: self.submit("start"))

    def dashboard(self):
        scroll = W.QScrollArea()
        scroll.setWidgetResizable(True)
        self.pages.addWidget(scroll)
        widget = W.QWidget()
        scroll.setWidget(widget)
        v = W.QVBoxLayout(widget)
        v.setContentsMargins(0, 3, 5, 0)
        v.setSpacing(9)
        actions = W.QHBoxLayout()
        self.start = button("▶   Khởi động hệ thống", lambda: self.submit("start"), "start")
        stop = button("Tắt an toàn", self.shutdown)
        actions.addWidget(self.start)
        actions.addWidget(stop)
        self.buttons.extend([self.start, stop])
        actions.addStretch()
        v.addLayout(actions)
        self.cards = []
        self.tiles = W.QGridLayout()
        self.values = {}
        for i, (key, caption) in enumerate((("cpu", "CPU · WSL"), ("ram", "RAM · WSL"), ("disk", "Ổ đĩa · WSL"), ("containers", "Container · Docker"))):
            card, box = block("card")
            box.addWidget(label(caption, "minor"))
            value = label("—", "value")
            box.addWidget(value)
            detail = label("Đang tải", "minor")
            box.addWidget(detail)
            self.values[key] = (value, detail)
            self.cards.append(card)
            self.tiles.addWidget(card, 0, i)
        v.addLayout(self.tiles)
        panel, pane = block()
        heading = W.QHBoxLayout()
        heading.addWidget(label("Dịch vụ", "section"))
        heading.addStretch()
        self.restart = button("Khởi động lại mục đã chọn", self.restart_selected)
        self.buttons.append(self.restart)
        heading.addWidget(self.restart)
        pane.addLayout(heading)
        self.table = W.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Thành phần", "Trạng thái", "Chi tiết"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.horizontalHeader().setSectionResizeMode(2, W.QHeaderView.Stretch)
        self.table.setColumnWidth(0, 148)
        self.table.setColumnWidth(1, 108)
        self.table.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(W.QAbstractItemView.SingleSelection)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(195)
        pane.addWidget(self.table)
        v.addWidget(panel, 2)
        panel, pane = block()
        row = W.QHBoxLayout()
        row.addWidget(label("Demo Cloudflare", "section"))
        row.addStretch()
        self.demo_state = label("Đang tải", "minor")
        row.addWidget(self.demo_state)
        pane.addLayout(row)
        self.url_label = label("Đang kiểm tra receipt…", "url")
        self.url_label.setWordWrap(True)
        self.url_label.setTextInteractionFlags(C.Qt.TextSelectableByMouse)
        pane.addWidget(self.url_label)
        row = W.QHBoxLayout()
        self.public_btn = button("Mở demo public", self.public_click)
        self.close_btn = button("Đóng demo", self.close_demo)
        self.copy_btn = button("Sao chép URL", self.copy)
        self.qr_btn = button("Mã QR", self.qr)
        for b in (self.public_btn, self.copy_btn, self.qr_btn, self.close_btn):
            row.addWidget(b)
        row.addStretch()
        pane.addLayout(row)
        v.addWidget(panel)
        self.footer = label("TLS và backup đang được kiểm tra…", "minor")
        self.footer.setWordWrap(True)
        v.addWidget(self.footer)

    def log_page(self):
        widget, box = block()
        self.log_text = W.QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumBlockCount(350)
        b = button("Đọc journal systemd", lambda: self.submit("logs"))
        self.buttons.append(b)
        box.addWidget(b, 0, C.Qt.AlignLeft)
        box.addWidget(self.log_text)
        self.pages.addWidget(widget)

    def backup_page(self):
        widget, box = block()
        self.backup_info = label("Chưa đọc receipt backup.")
        self.backup_info.setWordWrap(True)
        box.addWidget(label("Bản sao đã kiểm chứng", "section"))
        box.addWidget(self.backup_info)
        for key, caption in (("piano", "Sao lưu Piano Docker"), ("dev", "Sao lưu Studio Dev")):
            b = button(caption, lambda key=key: self.backup(key))
            box.addWidget(b, 0, C.Qt.AlignLeft)
            self.buttons.append(b)
        box.addStretch()
        self.pages.addWidget(widget)

    def settings_page(self):
        widget, box = block()
        box.addWidget(label("Khi đăng nhập Windows", "section"))
        auto = W.QCheckBox("Khởi động Control Center và các dịch vụ local")
        auto.setChecked(host.autorun())
        auto.clicked.connect(lambda checked: self.set_auto(auto, checked))
        box.addWidget(auto)
        mini = W.QCheckBox("Thu nhỏ xuống khay khi khởi động cùng Windows")
        mini.setChecked(self.settings.value("trayAtLogin", False, type=bool))
        mini.toggled.connect(lambda checked: self.settings.setValue("trayAtLogin", checked))
        box.addWidget(mini)
        box.addSpacing(12)
        box.addWidget(label("Đóng cửa sổ để tiếp tục giám sát từ khay hệ thống.", "minor"))
        box.addStretch()
        self.pages.addWidget(widget)

    def resizeEvent(self, event):
        if hasattr(self, "cards"):
            columns = 2 if event.size().width() < 940 else 4
            for i, card in enumerate(self.cards):
                self.tiles.addWidget(card, i // columns, i % columns)
            self.rail.setFixedWidth(154 if columns == 2 else 184)
        super().resizeEvent(event)

    def set_auto(self, control, enabled):
        try:
            host.set_autorun(enabled)
        except (OSError, RuntimeError) as exc:
            control.setChecked(host.autorun())
            W.QMessageBox.warning(self, TITLE, str(exc))

    def page(self, index):
        self.pages.setCurrentIndex(index)
        for i, b in enumerate(self.navs):
            b.setChecked(i == index)
        self.title.setText(self.navs[index].text())

    def record(self, text):
        self.log_text.appendPlainText(date(time.time()) + "   " + text)

    def submit(self, action):
        if self.worker:
            return
        self.worker = Work(action, self)
        self.worker.stage.connect(self.stage)
        self.worker.finished.connect(self.finished)
        for btn in self.buttons:
            btn.setEnabled(False)
        self.public_controls()
        self.progress.show()
        caption = {"start": "Đang khởi động", "status": "Đang kiểm tra", "stop": "Đang dừng",
                   "public": "Đang xác minh public", "close-demo": "Đang đóng demo", "logs": "Đang đọc nhật ký"}
        self.stage(caption.get(action, "Đang thực hiện") + " · " + action)
        self.worker.start()

    def stage(self, text):
        self.status_line.setText(text.splitlines()[-1][:260] if text else "")
        self.record(text)

    def finished(self):
        job = self.worker
        if job is None:
            return
        self.worker = None
        for btn in self.buttons:
            btn.setEnabled(True)
        self.progress.hide()
        if job.error:
            if job.action == "public" and "429" in job.error:
                self.retry_at = int(time.time()) + 120
                self.settings.setValue("publicRetryAt", self.retry_at)
                self.settings.sync()
            self.snapshot = {}
            self.render({})
            self.record(job.error)
            self.status_line.setText("Lỗi · " + job.error.splitlines()[-1][:200] + "   (xem Nhật ký)")
            if job.action == "public" and "429" in job.error:
                self.status_line.setText("Cloudflare đang giới hạn cấp URL. Có thể thử lại sau 2 phút.")
            elif job.action != "status":
                self.page(1)
        elif job.action == "logs":
            self.record(job.result["logs"] or "Chưa có bản ghi.")
            self.status_line.setText("Đã đọc nhật ký systemd.")
        else:
            self.snapshot = job.result
            if job.action in ("start", "stop") and not job.result.get("issue"):
                self.intentional_stop = job.action == "stop"
            self.render(job.result)
            self.stage("Cập nhật lúc " + date(job.result["checked"]))
            if job.result.get("issue"):
                self.record(job.result["issue"])
                self.status_line.setText("Lỗi · " + job.result["issue"].splitlines()[0])
            if job.action == "public" and self.url():
                self.open_url(self.url())
        job.deleteLater()
        self.public_controls()

    def render(self, d):
        def metric(key, value, note):
            a, b = self.values[key]
            a.setText(value)
            b.setText(note)
        cpu = d.get("cpu")
        metric("cpu", f"{cpu:g}%" if cpu is not None else "—", "Mức sử dụng")
        for key, field, scale in (("ram", "memory", 1024**2), ("disk", "disk", 1024**3)):
            sample = d.get(field)
            metric(key, f"{sample[0]/scale:.1f} GiB" if sample else "—",
                   f"trên {sample[1]/scale:.1f} GiB" if sample else "Chưa rõ")
        metric("containers", str(d.get("running", "—")), f"đang chạy · {d.get('stopped', '—')} đã dừng")
        kuma = d.get("kuma", {})
        counts = kuma.get("counts") if d.get("dashboard") == "up" else None
        counts_text = ("  ·  ".join(f"{counts.get(k, 0)} {k}" for k in ("Up", "Down", "Paused", "Pending", "Maintenance", "Unknown")
                                     if k in ("Up", "Down", "Paused") or counts.get(k)) if counts is not None else "Chưa rõ")
        wsl = d.get("wsl")
        rows = [("", f"WSL {wsl or ''}", "up" if wsl else "unknown", host.DISTRO),
                ("", "Docker Engine", "up" if d.get("engine") == "active" else "down" if d.get("engine") else "unknown",
                 d.get("engine", "—"))]
        services = d.get("services", {})
        expiries = d.get("expiry", {})
        for key in ("portainer", "kuma", "piano", "native", "staging", "preview"):
            s = services.get(key, {})
            port = {"portainer": "9446", "piano": "9448", "native": "8767", "staging": "9443", "preview": "9445"}.get(key)
            state = d.get("dashboard", "unknown") if key == "kuma" else s.get("state", "unknown")
            detail = counts_text if key == "kuma" else f"{port}  ·  " + (s.get("detail", "—") if not expiries.get(port)
                         else "HTTPS 200  ·  TLS đến " + date(expiries[port]) if state == "up" else s.get("detail", "—"))
            if self.intentional_stop and state == "down" and (key == "kuma" or s.get("detail") == "ConnectionRefusedError"):
                state, detail = "stopped", "Đã tắt theo yêu cầu"
            rows.append((key, NAMES[key], state, detail))
        tail = d.get("tailscale", "Unknown")
        rows.append(("", "Tailscale", "up" if tail == "Running" else "unknown" if tail == "Unknown" else "standby",
                     tail + "  ·  quản trị từ xa chờ duyệt"))
        selected = self.table.currentRow()
        self.table.setRowCount(len(rows))
        for i, (key, name, state, detail) in enumerate(rows):
            for j, cell in enumerate((name, STATE.get(state, state), detail)):
                item = W.QTableWidgetItem(cell)
                item.setData(C.Qt.UserRole, key)
                item.setToolTip(cell)
                if j == 1:
                    item.setForeground(G.QColor(GREEN if state == "up" else WARN if state == "down" else MUTED))
                self.table.setItem(i, j, item)
        if selected >= 0:
            self.table.selectRow(selected)
        public_kuma = kuma.get("public", "Chưa rõ")
        translated = {"Up, current hostname": "Up · đúng hostname", "Paused": "Tạm dừng",
                      "waiting for real heartbeat": "Chờ heartbeat", "no verified public URL": "Chưa xác minh URL"}
        self.demo_state.setText("Kuma · " + translated.get(public_kuma, public_kuma))
        self.url_label.setText(self.url() or ("Đã đóng" if d.get("public") == "closed" else d.get("public", "Chưa rõ")))
        backups = d.get("backups", {})
        summary = "  ·  ".join(f"{name} {date(backups.get(key))}" for key, name in (("piano", "Piano"), ("dev", "Dev")))
        self.footer.setText("Backup gần nhất   " + summary)
        self.backup_info.setText(summary + "\n" + d.get("backup", ["", "Chưa rõ"])[1] +
                                 ("\n" + d["metricsError"] if d.get("metricsError") else ""))

    def url(self):
        import time
        if time.time() - self.snapshot.get("checked", 0) > 120:
            return None
        return self.snapshot.get("url")

    def public_controls(self):
        for btn in (self.copy_btn, self.qr_btn):
            btn.setEnabled(bool(self.url()) and not self.worker)
        self.close_btn.setEnabled(bool(self.snapshot) and self.snapshot.get("public") != "closed" and not self.worker)
        remaining = max(0, self.retry_at - int(time.time())) if not self.url() else 0
        self.public_btn.setEnabled(not self.worker and not remaining)
        self.public_btn.setText(f"Thử lại sau {remaining} giây" if remaining else
                                "Thử mở lại demo" if self.retry_at and not self.url() else "Mở demo public")
        if remaining and not self.retry_timer.isActive():
            self.retry_timer.start(1000)
        elif not remaining:
            self.retry_timer.stop()

    def confirm(self, message):
        self.reveal()
        return self.confirm_dialog(message)

    def confirm_dialog(self, message):
        dialog = W.QMessageBox(W.QMessageBox.Question, TITLE, message, parent=self)
        yes = dialog.addButton("Xác nhận", W.QMessageBox.AcceptRole)
        cancel = dialog.addButton("Hủy", W.QMessageBox.RejectRole)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        return dialog.clickedButton() == yes

    def shutdown(self):
        if not self.worker and self.confirm("Đóng demo và dừng các dịch vụ Home Lab sau khi kiểm queue AI? URL public sẽ hết hiệu lực."):
            self.submit("stop")

    def restart_selected(self):
        item = self.table.currentItem()
        key = item.data(C.Qt.UserRole) if item else None
        if key not in NAMES:
            W.QMessageBox.information(self, TITLE, "Chọn Portainer, Kuma, Piano Docker hoặc một native preview trong bảng.")
        elif self.confirm("Khởi động lại riêng " + NAMES[key] + "?"):
            self.submit("restart-" + key)

    def backup(self, key):
        msg = ("Tạm dừng Piano Docker, backup mã hóa, thử restore rồi khôi phục các container đang chạy?"
               if key == "piano" else "Backup Dev đã đóng và kiểm restore sang volume riêng?")
        if self.confirm(msg):
            self.submit("backup-" + key)

    def public_click(self):
        if self.url():
            self.open_url(self.url())
        elif not self.worker and time.time() >= self.retry_at and self.confirm("Cho phép mở Studio Dev ra Internet bằng Quick Tunnel tạm thời? Security gate sẽ kiểm tra trước khi cung cấp URL."):
            self.submit("public")

    def close_demo(self):
        if self.confirm("Đóng riêng demo public? URL hiện tại sẽ hết hiệu lực."):
            self.submit("close-demo")

    def open_url(self, url):
        if url and (url in PORTALS.values() or host.PUBLIC.fullmatch(url)):
            G.QDesktopServices.openUrl(C.QUrl(url))

    def copy(self):
        if self.url():
            W.QApplication.clipboard().setText(self.url())
            self.status_line.setText("Đã sao chép URL public.")
        else:
            self.tray.showMessage(TITLE, "Chưa có URL đã xác minh gần đây.")

    def qr(self):
        url = self.url()
        if not url:
            return
        code = qrcode.QRCode(border=4)
        code.add_data(url)
        code.make(fit=True)
        bits = code.get_matrix()
        pix = G.QPixmap(len(bits), len(bits))
        pix.fill(G.QColor("white"))
        painter = G.QPainter(pix)
        painter.setPen(G.QColor("black"))
        for y, row in enumerate(bits):
            for x, dark in enumerate(row):
                if dark:
                    painter.drawPoint(x, y)
        painter.end()
        dialog = W.QDialog(self)
        dialog.setWindowTitle("Mở Piano Studio trên điện thoại")
        layout = W.QVBoxLayout(dialog)
        image = label("")
        image.setPixmap(pix.scaled(len(bits)*6, len(bits)*6))
        layout.addWidget(image, 0, C.Qt.AlignCenter)
        layout.addWidget(label(url))
        dialog.exec()

    def tray_click(self, reason):
        if reason in (W.QSystemTrayIcon.Trigger, W.QSystemTrayIcon.DoubleClick):
            self.reveal()

    def reveal(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        if not self.exiting and W.QSystemTrayIcon.isSystemTrayAvailable():
            event.ignore()
            self.hide()
        elif self.worker:
            event.ignore()
        else:
            event.accept()

    def quit_app(self):
        if self.worker:
            self.tray.showMessage(TITLE, "Chờ thao tác đang chạy hoàn tất trước khi thoát.")
            return
        self.exiting = True
        self.tray.hide()
        W.QApplication.quit()


def main():
    app = W.QApplication(sys.argv)
    app.setApplicationName(TITLE)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    folder = Path(os.environ["LOCALAPPDATA"]) / "TOTET/HomeLabControl"
    folder.mkdir(parents=True, exist_ok=True)
    lock = C.QLockFile(str(folder / "instance.lock"))
    lock.setStaleLockTime(0)
    channel = "totet-homelab-control-" + os.environ.get("USERNAME", "operator")
    if not lock.tryLock(0):
        for _ in range(20):
            client = N.QLocalSocket()
            client.connectToServer(channel)
            if client.waitForConnected(150):
                client.write(b"show")
                client.waitForBytesWritten(500)
                break
            C.QThread.msleep(100)
        return 0
    N.QLocalServer.removeServer(channel)
    server = N.QLocalServer()
    server.setSocketOptions(N.QLocalServer.UserAccessOption)
    if not server.listen(channel):
        raise RuntimeError(server.errorString())
    resource = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    window = Window(G.QIcon(str(resource / "control.ico")))

    def activate():
        conn = server.nextPendingConnection()
        conn.disconnectFromServer()
        conn.deleteLater()
        window.reveal()

    server.newConnection.connect(activate)
    if "--login" not in sys.argv or not window.settings.value("trayAtLogin", False, type=bool) or not W.QSystemTrayIcon.isSystemTrayAvailable():
        window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
