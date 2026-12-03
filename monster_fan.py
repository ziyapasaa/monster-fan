#!/usr/bin/env python3
"""
MonsterFan — CachyOS / Monster Abra A5 V13.4 (TongFang / Uniwill)
Özel Fan Kontrol Uygulaması (/dev/tuxedo_io W_UW_MODE + PyQt6)
"""

import ctypes
import fcntl
import glob
import json
import os
import signal
import struct
import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QPointF, pyqtSignal
from PyQt6.QtGui import (
    QAction,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QStyle,
    QStyleOptionSlider,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

# ---------------------------------------------------------------------------
# Linux ioctl sabitleri (tuxedo_io_ioctl.h ile birebir uyumlu)
# ---------------------------------------------------------------------------
_IOC_NRBITS = 8
_IOC_TYPEBITS = 8
_IOC_SIZEBITS = 14
_IOC_DIRBITS = 2

_IOC_NRSHIFT = 0
_IOC_TYPESHIFT = _IOC_NRSHIFT + _IOC_NRBITS
_IOC_SIZESHIFT = _IOC_TYPESHIFT + _IOC_TYPEBITS
_IOC_DIRSHIFT = _IOC_SIZESHIFT + _IOC_SIZEBITS

_IOC_NONE = 0
_IOC_WRITE = 1
_IOC_READ = 2

_PTR_SIZE = ctypes.sizeof(ctypes.c_void_p)


def _IOC(direction: int, ioc_type: int, nr: int, size: int) -> int:
    return (
        (direction << _IOC_DIRSHIFT)
        | (ioc_type << _IOC_TYPESHIFT)
        | (nr << _IOC_NRSHIFT)
        | (size << _IOC_SIZESHIFT)
    )


def _IO(ioc_type: int, nr: int) -> int:
    return _IOC(_IOC_NONE, ioc_type, nr, 0)


def _IOR(ioc_type: int, nr: int, size: int = _PTR_SIZE) -> int:
    return _IOC(_IOC_READ, ioc_type, nr, size)


def _IOW(ioc_type: int, nr: int, size: int = _PTR_SIZE) -> int:
    return _IOC(_IOC_WRITE, ioc_type, nr, size)


IOCTL_MAGIC = 0xEC
MAGIC_READ_UW = IOCTL_MAGIC + 3
MAGIC_WRITE_UW = IOCTL_MAGIC + 4

# Uniwill / TongFang (Monster Abra A5 V13.4)
R_UW_HW_IF_STR = _IOR(MAGIC_READ_UW, 0x00)
R_UW_FAN_TEMP = _IOR(MAGIC_READ_UW, 0x12)
R_UW_FAN_TEMP2 = _IOR(MAGIC_READ_UW, 0x13)
R_UW_MODE = _IOR(MAGIC_READ_UW, 0x14)
W_UW_MODE = _IOW(MAGIC_WRITE_UW, 0x12)
W_UW_FANAUTO = _IO(MAGIC_WRITE_UW, 0x14)

DEVICE_PATH = "/dev/tuxedo_io"
CONFIG_DIR = Path.home() / ".config" / "monster-fan"
CONFIG_FILE = CONFIG_DIR / "config.json"

# 0..8 manuel kademe -> EC 0x0751 (W_UW_MODE) haritası:
# -1: Otomatik (BIOS, 0x00)
#  0: Tam Sessiz / Fan Kapalı (0x80 = FAN_MODE_USER | 0)
# 1..7: Manuel Kademe (0x81..0x87 = FAN_MODE_USER | 1..7)
#  8: MAX BOOST %100 (0x40 = FAN_MODE_BOOST)
STEP_TO_EC_MODE = {
    -1: 0x00,
    0: 0x80,
    1: 0x81,
    2: 0x82,
    3: 0x83,
    4: 0x84,
    5: 0x85,
    6: 0x86,
    7: 0x87,
    8: 0x40,
}

STEP_LABELS = {
    -1: "Otomatik (BIOS)",
    0: "Tam Sessiz (Kapalı)",
    1: "Kademe 1 — Çok Sessiz",
    2: "Kademe 2 — Sessiz",
    3: "Kademe 3 — Düşük-Orta",
    4: "Kademe 4 — Dengeli",
    5: "Kademe 5 — Orta-Yüksek",
    6: "Kademe 6 — Oyun",
    7: "Kademe 7 — Çok Yüksek",
    8: "MAX BOOST (%100)",
}

STEP_SHORT = {
    0: "Kapalı",
    1: "K1",
    2: "K2",
    3: "K3",
    4: "K4",
    5: "K5",
    6: "K6",
    7: "K7",
    8: "MAX",
}

STEP_PCT = {-1: 0, 0: 0, 1: 15, 2: 28, 3: 42, 4: 55, 5: 68, 6: 80, 7: 92, 8: 100}

SILENT_WAKE_TEMP_C = 68   # Tam Sessiz (0x80) modunda bu sıcaklığa çıkarsa fan K2'ye uyanır
EMERGENCY_TEMP_C = 92     # Bu sıcaklığa ulaşırsa otomatik MAX BOOST (Kademe 8)

I18N = {
    "tr": {
        "win_title": "MonsterFan — Abra A5 V13.4 Kontrol",
        "iface_uw": "Uniwill / TongFang EC Kademeli Kontrol (/dev/tuxedo_io)",
        "iface_demo": "Demo Modu (Simülasyon)",
        "iface_err": "Bağlantı Hatası: ",
        "btn_silent_top": "🔇 Tam Sessiz",
        "btn_turbo_top": "⚡ MAX %100",
        "card_cpu": "CPU Sıcaklık & Aktif Fan",
        "card_gpu": "GPU Sıcaklık & Seviye",
        "mode_auto": "Otomatik (BIOS)",
        "mode_manual": "Manuel Kademe",
        "mode_curve": "Özel Fan Eğrisi",
        "tab_manual": "Manuel & Profiller",
        "tab_curve": "Özel Fan Eğrisi",
        "chk_exit": "Çıkışta BIOS Otomatik moda dön",
        "guard": f"Koruma: 0% modda ≥{SILENT_WAKE_TEMP_C}°C→K2 | ≥{EMERGENCY_TEMP_C}°C→MAX",
        "presets": [("🔇 Kapalı", 0), ("Sessiz (K2)", 2), ("Dengeli (K4)", 4), ("Oyun (K6)", 6), ("Turbo (MAX)", 8)],
        "slider_head": "Fan Kademesi (tıkla veya sürükleyip bırak)",
        "col_point": "Nokta",
        "col_temp": "Sıcaklık (°C)",
        "col_step": "Fan Kademesi (0=Kapalı, 8=MAX)",
        "spin_prefix": "Kademe ",
        "btn_curve_on": "Özel Fan Eğrisini Etkinleştir",
        "tray_show": "Pencereyi Göster",
        "tray_quit": "Çıkış",
        "bios_auto": "BIOS Otomatik",
        "fan_off": "Fan Kapalı (%0)",
        "approx_pct": "Yaklaşık %{pct}",
        "step_short_0": "Kapalı",
        "steps": {
            -1: "Otomatik (BIOS)",
            0: "Tam Sessiz (Kapalı)",
            1: "Kademe 1 — Çok Sessiz",
            2: "Kademe 2 — Sessiz",
            3: "Kademe 3 — Düşük-Orta",
            4: "Kademe 4 — Dengeli",
            5: "Kademe 5 — Orta-Yüksek",
            6: "Kademe 6 — Oyun",
            7: "Kademe 7 — Çok Yüksek",
            8: "MAX BOOST (%100)",
        },
        "lang_btn": "EN",
    },
    "en": {
        "win_title": "MonsterFan — Abra A5 V13.4 Control",
        "iface_uw": "Uniwill / TongFang EC Stepped Control (/dev/tuxedo_io)",
        "iface_demo": "Demo Mode (Simulation)",
        "iface_err": "Connection Error: ",
        "btn_silent_top": "🔇 Silent Off",
        "btn_turbo_top": "⚡ MAX 100%",
        "card_cpu": "CPU Temp & Active Fan",
        "card_gpu": "GPU Temp & Level",
        "mode_auto": "Auto (BIOS)",
        "mode_manual": "Manual Step",
        "mode_curve": "Custom Fan Curve",
        "tab_manual": "Manual & Presets",
        "tab_curve": "Custom Fan Curve",
        "chk_exit": "Return to BIOS Auto on exit",
        "guard": f"Guard: 0% wakes ≥{SILENT_WAKE_TEMP_C}°C→K2 | ≥{EMERGENCY_TEMP_C}°C→MAX",
        "presets": [("🔇 Off", 0), ("Silent (K2)", 2), ("Balanced (K4)", 4), ("Gaming (K6)", 6), ("Turbo (MAX)", 8)],
        "slider_head": "Fan Step (click or drag & release)",
        "col_point": "Point",
        "col_temp": "Temp (°C)",
        "col_step": "Fan Step (0=Off, 8=MAX)",
        "spin_prefix": "Step ",
        "btn_curve_on": "Enable Custom Fan Curve",
        "tray_show": "Show Window",
        "tray_quit": "Quit",
        "bios_auto": "BIOS Auto",
        "fan_off": "Fan Off (0%)",
        "approx_pct": "Approx. {pct}%",
        "step_short_0": "Off",
        "steps": {
            -1: "Auto (BIOS)",
            0: "Silent (Fan Off)",
            1: "Level 1 — Ultra Quiet",
            2: "Level 2 — Quiet",
            3: "Level 3 — Low-Mid",
            4: "Level 4 — Balanced",
            5: "Level 5 — Mid-High",
            6: "Level 6 — Gaming",
            7: "Level 7 — Very High",
            8: "MAX BOOST (100%)",
        },
        "lang_btn": "TR",
    },
}

DEFAULT_CURVE = [
    {"temp": 45, "step": 0},
    {"temp": 55, "step": 2},
    {"temp": 65, "step": 4},
    {"temp": 75, "step": 6},
    {"temp": 85, "step": 8},
]



def ec_mode_to_step(mode_val: int | None) -> int:
    if mode_val is None or mode_val <= 0:
        return -1  # BIOS Otomatik
    if mode_val & 0x40:
        return 8   # MAX BOOST
    if mode_val & 0x80:
        return max(0, min(7, mode_val & 0x07))  # 0 = Kapalı, 1..7 = K1..K7
    return -1


# ---------------------------------------------------------------------------
# Tıklanan noktaya birebir zıplayan hassas QSlider (pageStep=10 hatasını önler)
# ---------------------------------------------------------------------------
class ClickSlider(QSlider):
    stepCommitted = pyqtSignal(int)

    def __init__(self, orientation, parent=None):
        super().__init__(orientation, parent)
        self.setSingleStep(1)
        self.setPageStep(1)

    def _value_from_pos(self, x: float) -> int:
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        groove = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderGroove, self
        )
        handle = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderHandle, self
        )
        span = max(1, groove.width() - handle.width())
        pos = x - groove.x() - handle.width() / 2.0
        ratio = max(0.0, min(1.0, pos / span))
        return round(self.minimum() + ratio * (self.maximum() - self.minimum()))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            val = self._value_from_pos(event.position().x())
            self.setValue(val)
            self.setSliderDown(True)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            val = self._value_from_pos(event.position().x())
            self.setValue(val)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isSliderDown():
            val = self._value_from_pos(event.position().x())
            self.setValue(val)
            self.setSliderDown(False)
            self.stepCommitted.emit(val)
            event.accept()
            return
        super().mouseReleaseEvent(event)


# ---------------------------------------------------------------------------
# Donanım katmanı (/dev/tuxedo_io W_UW_MODE + coretemp / nvidia-smi)
# ---------------------------------------------------------------------------
class MonsterBackend:
    def __init__(self, demo: bool = False):
        self.demo = demo
        self.fd: int | None = None
        self.interface: str = "demo" if demo else "none"
        self.error_msg: str = ""
        self._demo_step = -1
        self._last_ec_mode = -1
        self._coretemp_path = self._find_coretemp()

        if not demo:
            self.connect()

    @staticmethod
    def _find_coretemp() -> str | None:
        for name_file in glob.glob("/sys/class/hwmon/hwmon*/name"):
            try:
                if Path(name_file).read_text().strip() == "coretemp":
                    temp_in = Path(name_file).parent / "temp1_input"
                    if temp_in.exists():
                        return str(temp_in)
            except OSError:
                continue
        return None

    def _read_coretemp(self) -> int | None:
        if not self._coretemp_path:
            return None
        try:
            raw = int(Path(self._coretemp_path).read_text().strip())
            return round(raw / 1000)
        except (OSError, ValueError):
            return None

    @staticmethod
    def _read_nvidia_temp() -> int | None:
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                stderr=subprocess.DEVNULL,
                timeout=0.8,
                text=True,
            ).strip()
            if out:
                return int(out.splitlines()[0].strip())
        except Exception:
            return None
        return None

    def connect(self) -> bool:
        self.close()
        if not os.path.exists(DEVICE_PATH):
            self.error_msg = f"{DEVICE_PATH} bulunamadı (tuxedo_io modülü yüklü mü?)."
            self.interface = "none"
            return False

        try:
            self.fd = os.open(DEVICE_PATH, os.O_RDWR)
        except PermissionError:
            self.error_msg = (
                f"{DEVICE_PATH} erişim izni yok. udev kuralını uygulayın "
                "veya 'sudo monster-fan' ile çalıştırın."
            )
            self.interface = "none"
            return False
        except OSError as exc:
            self.error_msg = f"{DEVICE_PATH} açılamadı: {exc}"
            self.interface = "none"
            return False

        uw_str = self._ioctl_read_str(R_UW_HW_IF_STR)
        if uw_str or self._ioctl_read_int(R_UW_MODE) is not None:
            self.interface = "uniwill"
            self.error_msg = ""
            return True

        self.error_msg = "tuxedo_io açıldı ancak Uniwill arayüzü yanıt vermedi."
        self.interface = "none"
        return False

    def close(self):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None

    def _ioctl_read_str(self, req: int) -> str:
        if self.fd is None:
            return ""
        buf = bytearray(64)
        try:
            fcntl.ioctl(self.fd, req, buf, True)
            return buf.split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
        except OSError:
            return ""

    def _ioctl_read_int(self, req: int) -> int | None:
        if self.fd is None:
            return None
        buf = bytearray(8)
        try:
            fcntl.ioctl(self.fd, req, buf, True)
            return struct.unpack_from("<i", buf, 0)[0]
        except OSError:
            return None

    def _ioctl_write_int(self, req: int, value: int) -> bool:
        if self.fd is None:
            return False
        buf = bytearray(8)
        struct.pack_into("<i", buf, 0, int(value))
        try:
            fcntl.ioctl(self.fd, req, buf, False)
            return True
        except OSError:
            return False

    def read_status(self) -> dict:
        if self.demo:
            return {
                "step": self._demo_step,
                "pct": STEP_PCT[self._demo_step],
                "temp1": 46,
                "temp2": 38,
                "ok": True,
            }

        if self.interface == "uniwill":
            t1 = self._ioctl_read_int(R_UW_FAN_TEMP)
            t2 = self._ioctl_read_int(R_UW_FAN_TEMP2)
            mode_val = self._ioctl_read_int(R_UW_MODE)

            if t1 is None or t1 <= 0 or t1 > 120:
                t1 = self._read_coretemp() or 0
            if t2 is None or t2 <= 0 or t2 > 120:
                t2 = self._read_nvidia_temp() or 0

            step = ec_mode_to_step(mode_val)
            return {
                "step": step,
                "pct": STEP_PCT[step],
                "temp1": t1,
                "temp2": t2,
                "ok": True,
            }

        return {
            "step": -1,
            "pct": 0,
            "temp1": self._read_coretemp() or 0,
            "temp2": self._read_nvidia_temp() or 0,
            "ok": False,
        }

    def set_step(self, step: int) -> bool:
        step = max(-1, min(8, int(step)))
        if self.demo:
            self._demo_step = step
            return True

        if self.interface != "uniwill" or self.fd is None:
            return False

        if step == -1:
            return self.set_auto()

        ec_val = STEP_TO_EC_MODE[step]

        # Önce varsa eski full-fan kilidini temizle
        if self._last_ec_mode == 0x40 and ec_val != 0x40:
            try:
                fcntl.ioctl(self.fd, W_UW_FANAUTO, 0)
            except OSError:
                pass

        ok = self._ioctl_write_int(W_UW_MODE, ec_val)
        if ok:
            self._last_ec_mode = ec_val
        return ok

    def set_auto(self) -> bool:
        if self.demo:
            self._demo_step = -1
            return True

        if self.interface == "uniwill" and self.fd is not None:
            try:
                fcntl.ioctl(self.fd, W_UW_FANAUTO, 0)
            except OSError:
                pass
            ok = self._ioctl_write_int(W_UW_MODE, 0x00)
            self._last_ec_mode = 0x00
            return ok
        return False


# ---------------------------------------------------------------------------
# Eğri hesaplama (sıcaklık -> 0..8 kademe)
# ---------------------------------------------------------------------------
def evaluate_curve_step(temp_c: int, curve_points: list[dict]) -> int:
    if not curve_points:
        return 4
    pts = sorted(curve_points, key=lambda p: p["temp"])
    if temp_c <= pts[0]["temp"]:
        return int(pts[0]["step"])
    if temp_c >= pts[-1]["temp"]:
        return int(pts[-1]["step"])

    for i in range(len(pts) - 1):
        t0, s0 = pts[i]["temp"], pts[i]["step"]
        t1, s1 = pts[i + 1]["temp"], pts[i + 1]["step"]
        if t0 <= temp_c <= t1:
            if t1 == t0:
                return int(s1)
            ratio = (temp_c - t0) / (t1 - t0)
            return round(s0 + ratio * (s1 - s0))
    return int(pts[-1]["step"])


# ---------------------------------------------------------------------------
# Fan Eğrisi Grafik Bileşeni (QPainter)
# ---------------------------------------------------------------------------
class CurveGraphWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(175)
        self.points: list[dict] = list(DEFAULT_CURVE)
        self.current_temp: int = 0
        self.current_step: int = 0

    def update_data(self, points: list[dict], current_temp: int, current_step: int):
        self.points = sorted(points, key=lambda p: p["temp"])
        self.current_temp = current_temp
        self.current_step = max(0, current_step)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        ml, mr, mt, mb = 44, 18, 14, 28
        gw, gh = max(10, w - ml - mr), max(10, h - mt - mb)

        painter.fillRect(0, 0, w, h, QColor("#151921"))

        grid_pen = QPen(QColor("#252c3a"), 1, Qt.PenStyle.DashLine)
        text_pen = QPen(QColor("#8b95a5"))
        painter.setFont(QFont("Sans Serif", 8))

        for st in (0, 2, 4, 6, 8):
            y = mt + gh - (st / 8.0) * gh
            painter.setPen(grid_pen)
            painter.drawLine(ml, int(y), ml + gw, int(y))
            painter.setPen(text_pen)
            lbl = "MAX" if st == 8 else ("0%" if st == 0 else f"K{st}")
            painter.drawText(6, int(y) + 4, lbl)

        min_t, max_t = 30, 100
        for t in range(30, 101, 10):
            x = ml + ((t - min_t) / (max_t - min_t)) * gw
            painter.setPen(grid_pen)
            painter.drawLine(int(x), mt, int(x), mt + gh)
            painter.setPen(text_pen)
            painter.drawText(int(x) - 10, h - 8, f"{t}°")

        def to_xy(temp_val: float, step_val: float) -> QPointF:
            tx = max(min_t, min(max_t, temp_val))
            sx = max(0, min(8, step_val))
            x = ml + ((tx - min_t) / (max_t - min_t)) * gw
            y = mt + gh - (sx / 8.0) * gh
            return QPointF(x, y)

        if self.points:
            path = QPainterPath()
            path.moveTo(to_xy(min_t, self.points[0]["step"]))
            for pt in self.points:
                path.lineTo(to_xy(pt["temp"], pt["step"]))
            path.lineTo(to_xy(max_t, self.points[-1]["step"]))

            painter.setPen(QPen(QColor("#00d4aa"), 2.5))
            painter.drawPath(path)

            painter.setBrush(QColor("#00d4aa"))
            painter.setPen(QPen(QColor("#0f131a"), 2))
            for pt in self.points:
                painter.drawEllipse(to_xy(pt["temp"], pt["step"]), 5, 5)

        if self.current_temp > 0:
            xy = to_xy(self.current_temp, self.current_step)
            painter.setBrush(QColor("#ff6b6b"))
            painter.setPen(QPen(QColor("#ffffff"), 1.5))
            painter.drawEllipse(xy, 6, 6)


# ---------------------------------------------------------------------------
# Stil & Tray İkonu
# ---------------------------------------------------------------------------
DARK_QSS = """
QMainWindow, QWidget {
    background-color: #0f131a;
    color: #e6edf3;
    font-family: "Inter", "Noto Sans", "Sans Serif";
    font-size: 13px;
}
QFrame#Card {
    background-color: #161b24;
    border: 1px solid #262e3d;
    border-radius: 12px;
}
QLabel#Title {
    font-size: 18px;
    font-weight: 700;
    color: #ffffff;
}
QLabel#Subtitle {
    font-size: 12px;
    color: #8b95a5;
}
QLabel#BigMetric {
    font-size: 26px;
    font-weight: 700;
    color: #00d4aa;
}
QPushButton {
    background-color: #1f2633;
    color: #e6edf3;
    border: 1px solid #303a4d;
    border-radius: 8px;
    padding: 8px 10px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #293345;
    border-color: #00d4aa;
}
QPushButton:checked {
    background-color: #00d4aa;
    color: #0b0f14;
    border-color: #00d4aa;
}
QPushButton#StepBtn {
    padding: 5px 4px;
    font-size: 11px;
    border-radius: 6px;
}
QPushButton#SilentBtn {
    background-color: #182735;
    border-color: #38bdf8;
    color: #7dd3fc;
}
QPushButton#SilentBtn:hover {
    background-color: #38bdf8;
    color: #0b0f14;
}
QPushButton#DangerBtn {
    background-color: #2d1b22;
    border-color: #ff5c77;
    color: #ff8fa3;
}
QPushButton#DangerBtn:hover {
    background-color: #ff5c77;
    color: #0b0f14;
}
QSlider::groove:horizontal {
    height: 8px;
    background: #252d3d;
    border-radius: 4px;
}
QSlider::handle:horizontal {
    background: #00d4aa;
    width: 18px;
    height: 18px;
    margin: -5px 0;
    border-radius: 9px;
}
QSlider::sub-page:horizontal {
    background: #00d4aa;
    border-radius: 4px;
}
QTabWidget::pane {
    border: 1px solid #262e3d;
    border-radius: 10px;
    background: #161b24;
    padding: 10px;
}
QTabBar::tab {
    background: #161b24;
    color: #8b95a5;
    padding: 8px 16px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 4px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background: #1f2633;
    color: #00d4aa;
}
QSpinBox {
    background: #0f131a;
    border: 1px solid #303a4d;
    border-radius: 6px;
    padding: 4px 6px;
    color: #e6edf3;
}
"""


def build_tray_icon(accent: str = "#00d4aa") -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#161b24"))
    p.setPen(QPen(QColor(accent), 4))
    p.drawEllipse(6, 6, 52, 52)
    p.setBrush(QColor(accent))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(26, 26, 12, 12)
    for angle in (0, 120, 240):
        p.save()
        p.translate(32, 32)
        p.rotate(angle)
        p.drawRoundedRect(-5, -24, 10, 18, 5, 5)
        p.restore()
    p.end()
    return QIcon(pix)


# ---------------------------------------------------------------------------
# Ana Pencere
# ---------------------------------------------------------------------------
class MonsterFanWindow(QMainWindow):
    def __init__(self, backend: MonsterBackend):
        super().__init__()
        self.backend = backend
        self.lang = "tr"
        self.mode = "auto"  # "auto" | "manual" | "curve"
        self.manual_step = 2
        self.curve_points = [dict(p) for p in DEFAULT_CURVE]
        self.auto_on_exit = True
        self.last_curve_step = -1
        self.emergency_active = False
        self.silent_guard_active = False

        self._load_config()
        self.setWindowTitle("MonsterFan — Abra A5 V13.4 Kontrol")
        self.setMinimumSize(580, 620)
        self.setWindowIcon(build_tray_icon())

        self._build_ui()
        self._build_tray()
        self._apply_mode_ui()
        self._apply_language()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1500)
        self._tick()

    def _load_config(self):
        if not CONFIG_FILE.exists():
            return
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if data.get("lang") in ("tr", "en"):
                self.lang = data["lang"]
            self.mode = data.get("mode", "auto")
            self.auto_on_exit = data.get("auto_on_exit", True)
            self.manual_step = max(0, min(8, int(data.get("manual_step", 2))))
            pts = data.get("curve")
            if isinstance(pts, list) and len(pts) >= 2 and "step" in pts[0]:
                self.curve_points = pts
        except Exception:
            pass

    def _save_config(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            payload = {
                "lang": self.lang,
                "mode": self.mode,
                "auto_on_exit": self.auto_on_exit,
                "manual_step": self.slider_step.value(),
                "curve": self.curve_points,
            }
            CONFIG_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _tr(self, key: str):
        return I18N[self.lang][key]

    def _step_label(self, step: int) -> str:
        return I18N[self.lang]["steps"][step]

    def _toggle_lang(self):
        self.lang = "en" if self.lang == "tr" else "tr"
        self._apply_language()
        self._save_config()

    def _apply_language(self):
        self.setWindowTitle(self._tr("win_title"))
        iface_text = {
            "uniwill": self._tr("iface_uw"),
            "demo": self._tr("iface_demo"),
        }.get(self.backend.interface, f"{self._tr('iface_err')}{self.backend.error_msg}")
        self.lbl_status.setText(iface_text)
        self.btn_lang.setText(self._tr("lang_btn"))
        self.btn_silent_top.setText(self._tr("btn_silent_top"))
        self.btn_turbo_top.setText(self._tr("btn_turbo_top"))
        self.lbl_card_cpu_title.setText(self._tr("card_cpu"))
        self.lbl_card_gpu_title.setText(self._tr("card_gpu"))
        self.btn_mode_auto.setText(self._tr("mode_auto"))
        self.btn_mode_manual.setText(self._tr("mode_manual"))
        self.btn_mode_curve.setText(self._tr("mode_curve"))
        self.tabs.setTabText(0, self._tr("tab_manual"))
        self.tabs.setTabText(1, self._tr("tab_curve"))
        self.chk_auto_exit.setText(self._tr("chk_exit"))
        self.lbl_guard.setText(self._tr("guard"))

        for btn, (label, _) in zip(self.preset_buttons, self._tr("presets")):
            btn.setText(label)
        self.lbl_slider_head.setText(self._tr("slider_head"))
        self.lbl_step_val.setText(self._step_label(self.slider_step.value()))
        self.step_buttons[0].setText(self._tr("step_short_0"))

        self.lbl_col_point.setText(self._tr("col_point"))
        self.lbl_col_temp.setText(self._tr("col_temp"))
        self.lbl_col_step.setText(self._tr("col_step"))
        for _, sp_s in self.curve_spinners:
            sp_s.setPrefix(self._tr("spin_prefix"))
        self.btn_curve_activate.setText(self._tr("btn_curve_on"))

        # Tray menu
        self.act_show.setText(self._tr("tray_show"))
        self.act_auto.setText(self._tr("mode_auto"))
        self.act_curve.setText(self._tr("mode_curve"))
        self.act_quit.setText(self._tr("tray_quit"))
        tray_steps = {
            0: self._step_label(0),
            2: self._step_label(2),
            4: self._step_label(4),
            6: self._step_label(6),
            8: f"⚡ {self._step_label(8)}",
        }
        for st, act in self.tray_step_actions.items():
            act.setText(tray_steps[st])

        self._tick()

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # Üst başlık
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        lbl_title = QLabel("MonsterFan")
        lbl_title.setObjectName("Title")
        self.lbl_status = QLabel("")
        self.lbl_status.setObjectName("Subtitle")
        title_box.addWidget(lbl_title)
        title_box.addWidget(self.lbl_status)
        header.addLayout(title_box)
        header.addStretch()

        self.btn_silent_top = QPushButton()
        self.btn_silent_top.setObjectName("SilentBtn")
        self.btn_silent_top.clicked.connect(lambda: self._apply_preset(0))
        header.addWidget(self.btn_silent_top)

        self.btn_turbo_top = QPushButton()
        self.btn_turbo_top.setObjectName("DangerBtn")
        self.btn_turbo_top.clicked.connect(lambda: self._apply_preset(8))
        header.addWidget(self.btn_turbo_top)

        self.btn_lang = QPushButton("EN")
        self.btn_lang.setFixedWidth(44)
        self.btn_lang.clicked.connect(self._toggle_lang)
        header.addWidget(self.btn_lang)
        main_layout.addLayout(header)

        # Sensör kartları
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.lbl_card_cpu_title, self.lbl_cpu_temp, self.lbl_fan_state = self._make_sensor_card(cards)
        self.lbl_card_gpu_title, self.lbl_gpu_temp, self.lbl_fan_pct = self._make_sensor_card(cards)
        main_layout.addLayout(cards)

        # Mod butonları
        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        self.btn_mode_auto = QPushButton()
        self.btn_mode_manual = QPushButton()
        self.btn_mode_curve = QPushButton()
        for btn, m in (
            (self.btn_mode_auto, "auto"),
            (self.btn_mode_manual, "manual"),
            (self.btn_mode_curve, "curve"),
        ):
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, mode_name=m: self.set_mode(mode_name))
            mode_row.addWidget(btn)
        main_layout.addLayout(mode_row)

        # Sekmeler
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_manual_tab(), "")
        self.tabs.addTab(self._build_curve_tab(), "")
        main_layout.addWidget(self.tabs)

        # Alt güvenlik satırı
        footer = QHBoxLayout()
        self.chk_auto_exit = QCheckBox()
        self.chk_auto_exit.setChecked(self.auto_on_exit)
        self.chk_auto_exit.toggled.connect(self._on_auto_exit_toggled)
        footer.addWidget(self.chk_auto_exit)
        footer.addStretch()
        self.lbl_guard = QLabel()
        self.lbl_guard.setObjectName("Subtitle")
        footer.addWidget(self.lbl_guard)
        main_layout.addLayout(footer)

    def _make_sensor_card(self, parent_layout: QHBoxLayout):
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lbl_t = QLabel()
        lbl_t.setObjectName("Subtitle")
        lbl_temp = QLabel("-- °C")
        lbl_temp.setObjectName("BigMetric")
        lbl_sub = QLabel("--")
        lbl_sub.setStyleSheet("font-size: 13px; font-weight: 600; color: #c9d1d9;")
        lay.addWidget(lbl_t)
        lay.addWidget(lbl_temp)
        lay.addWidget(lbl_sub)
        parent_layout.addWidget(card)
        return lbl_t, lbl_temp, lbl_sub

    def _build_manual_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(14)

        preset_row = QHBoxLayout()
        self.preset_buttons: list[QPushButton] = []
        for label, step in self._tr("presets"):
            b = QPushButton(label)
            b.clicked.connect(lambda _, s=step: self._apply_preset(s))
            preset_row.addWidget(b)
            self.preset_buttons.append(b)
        lay.addLayout(preset_row)

        head = QHBoxLayout()
        self.lbl_slider_head = QLabel()
        head.addWidget(self.lbl_slider_head)
        head.addStretch()
        self.lbl_step_val = QLabel()
        self.lbl_step_val.setStyleSheet("color: #00d4aa; font-weight: 700;")
        head.addWidget(self.lbl_step_val)
        lay.addLayout(head)

        self.slider_step = ClickSlider(Qt.Orientation.Horizontal)
        self.slider_step.setRange(0, 8)
        self.slider_step.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.slider_step.setTickInterval(1)
        self.slider_step.setValue(self.manual_step)
        self.slider_step.valueChanged.connect(self._on_step_preview)
        self.slider_step.stepCommitted.connect(self._apply_preset)
        lay.addWidget(self.slider_step)

        ticks_row = QHBoxLayout()
        ticks_row.setSpacing(4)
        self.step_buttons: dict[int, QPushButton] = {}
        for st in range(9):
            btn = QPushButton(STEP_SHORT[st])
            btn.setObjectName("StepBtn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _, s=st: self._apply_preset(s))
            ticks_row.addWidget(btn)
            self.step_buttons[st] = btn
        lay.addLayout(ticks_row)

        lay.addStretch()
        return w

    def _build_curve_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        self.graph = CurveGraphWidget()
        lay.addWidget(self.graph)

        grid = QGridLayout()
        self.lbl_col_point = QLabel()
        self.lbl_col_temp = QLabel()
        self.lbl_col_step = QLabel()
        grid.addWidget(self.lbl_col_point, 0, 0)
        grid.addWidget(self.lbl_col_temp, 0, 1)
        grid.addWidget(self.lbl_col_step, 0, 2)

        self.curve_spinners: list[tuple[QSpinBox, QSpinBox]] = []
        for idx, pt in enumerate(self.curve_points):
            grid.addWidget(QLabel(f"#{idx + 1}"), idx + 1, 0)
            sp_t = QSpinBox()
            sp_t.setRange(30, 95)
            sp_t.setSuffix(" °C")
            sp_t.setValue(int(pt["temp"]))
            sp_s = QSpinBox()
            sp_s.setRange(0, 8)
            sp_s.setValue(int(pt["step"]))
            sp_t.valueChanged.connect(self._on_curve_edited)
            sp_s.valueChanged.connect(self._on_curve_edited)
            grid.addWidget(sp_t, idx + 1, 1)
            grid.addWidget(sp_s, idx + 1, 2)
            self.curve_spinners.append((sp_t, sp_s))

        lay.addLayout(grid)

        self.btn_curve_activate = QPushButton()
        self.btn_curve_activate.clicked.connect(lambda: self.set_mode("curve"))
        lay.addWidget(self.btn_curve_activate)
        return w

    def _build_tray(self):
        self.tray = QSystemTrayIcon(build_tray_icon(), self)
        menu = QMenu()
        self.act_show = QAction(self)
        self.act_show.triggered.connect(self._restore_window)
        menu.addAction(self.act_show)
        menu.addSeparator()

        self.act_auto = QAction(self)
        self.act_auto.triggered.connect(lambda: self.set_mode("auto"))
        menu.addAction(self.act_auto)

        self.tray_step_actions: dict[int, QAction] = {}
        for step in (0, 2, 4, 6, 8):
            act = QAction(self)
            act.triggered.connect(lambda _, s=step: self._apply_preset(s))
            menu.addAction(act)
            self.tray_step_actions[step] = act

        self.act_curve = QAction(self)
        self.act_curve.triggered.connect(lambda: self.set_mode("curve"))
        menu.addAction(self.act_curve)

        menu.addSeparator()
        self.act_quit = QAction(self)
        self.act_quit.triggered.connect(self._quit_app)
        menu.addAction(self.act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    # --- Olaylar ---
    def _restore_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.isVisible():
                self.hide()
            else:
                self._restore_window()

    def _on_auto_exit_toggled(self, checked: bool):
        self.auto_on_exit = checked
        self._save_config()

    def _on_step_preview(self, step: int):
        """Sürüklerken sadece etiketi günceller, EC'yi yormaz."""
        self.lbl_step_val.setText(self._step_label(step))
        for st, btn in self.step_buttons.items():
            btn.setChecked(st == step)

    def _apply_preset(self, step: int):
        step = max(0, min(8, int(step)))
        self.slider_step.blockSignals(True)
        self.slider_step.setValue(step)
        self.slider_step.blockSignals(False)
        self.manual_step = step
        self.silent_guard_active = False
        self._on_step_preview(step)
        self.set_mode("manual")

    def _on_curve_edited(self):
        self.curve_points = [
            {"temp": sp_t.value(), "step": sp_s.value()}
            for sp_t, sp_s in self.curve_spinners
        ]
        self._save_config()
        self.last_curve_step = -1
        self._tick()

    def set_mode(self, mode: str):
        self.mode = mode
        self.last_curve_step = -1
        self.silent_guard_active = False
        self._apply_mode_ui()
        if mode == "auto":
            self.backend.set_auto()
        elif mode == "manual":
            self.backend.set_step(self.manual_step)
        elif mode == "curve":
            self._tick()
        self._save_config()

    def _apply_mode_ui(self):
        self.btn_mode_auto.setChecked(self.mode == "auto")
        self.btn_mode_manual.setChecked(self.mode == "manual")
        self.btn_mode_curve.setChecked(self.mode == "curve")
        for st, btn in self.step_buttons.items():
            btn.setChecked(self.mode == "manual" and st == self.manual_step)
        if self.mode == "curve":
            self.tabs.setCurrentIndex(1)
        elif self.mode == "manual":
            self.tabs.setCurrentIndex(0)

    @staticmethod
    def _temp_color(temp: int) -> str:
        if temp >= 85:
            return "#ff5c77"
        if temp >= 70:
            return "#f5a623"
        return "#00d4aa"

    def _tick(self):
        st = self.backend.read_status()
        t1, t2 = st["temp1"], st["temp2"]
        cur_step = st["step"]
        cur_pct = st["pct"]

        self.lbl_cpu_temp.setText(f"{t1} °C" if t1 > 0 else "-- °C")
        self.lbl_cpu_temp.setStyleSheet(
            f"font-size: 26px; font-weight: 700; color: {self._temp_color(t1)};"
        )
        self.lbl_fan_state.setText(self._step_label(cur_step))

        self.lbl_gpu_temp.setText(f"{t2} °C" if t2 > 0 else "-- °C")
        self.lbl_gpu_temp.setStyleSheet(
            f"font-size: 26px; font-weight: 700; color: {self._temp_color(t2)};"
        )
        if cur_step == -1:
            self.lbl_fan_pct.setText(self._tr("bios_auto"))
        elif cur_step == 0:
            self.lbl_fan_pct.setText(self._tr("fan_off"))
        else:
            self.lbl_fan_pct.setText(self._tr("approx_pct").format(pct=cur_pct))

        max_temp = max(t1, t2)

        # 1) Acil aşırı ısınma koruması (≥92°C -> MAX)
        if max_temp >= EMERGENCY_TEMP_C and self.mode != "auto":
            self.emergency_active = True
            self.backend.set_step(8)
        elif self.emergency_active and max_temp <= EMERGENCY_TEMP_C - 5:
            self.emergency_active = False

        # 2) Tam Sessiz (0x80) ısı koruması: ≥68°C olursa fanı K2'ye uyandır, ≤58°C olunca geri kapat
        if self.mode == "manual" and self.manual_step == 0 and not self.emergency_active:
            if max_temp >= SILENT_WAKE_TEMP_C and not self.silent_guard_active:
                self.silent_guard_active = True
                self.backend.set_step(2)
            elif self.silent_guard_active and max_temp <= SILENT_WAKE_TEMP_C - 10:
                self.silent_guard_active = False
                self.backend.set_step(0)

        # 3) Özel eğri modu
        if self.mode == "curve" and not self.emergency_active and max_temp > 0:
            target_step = evaluate_curve_step(max_temp, self.curve_points)
            if target_step != self.last_curve_step:
                self.backend.set_step(target_step)
                self.last_curve_step = target_step

        self.graph.update_data(self.curve_points, max_temp, cur_step)
        self.tray.setToolTip(
            f"MonsterFan ({self._step_label(cur_step)})\nCPU: {t1}°C | GPU: {t2}°C"
        )

    def closeEvent(self, event):
        if self.tray.isVisible():
            self.hide()
            event.ignore()
        else:
            self._quit_app()

    def _quit_app(self):
        self.timer.stop()
        if self.auto_on_exit:
            self.backend.set_auto()
        self.backend.close()
        self.tray.hide()
        QApplication.quit()


def main():
    demo = "--demo" in sys.argv
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_QSS)
    app.setQuitOnLastWindowClosed(False)

    backend = MonsterBackend(demo=demo)
    win = MonsterFanWindow(backend)

    def _handle_sig(*_):
        win._quit_app()

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    win.show()

    if not demo and backend.interface == "none":
        QMessageBox.warning(
            win,
            "Sürücü / İzin Uyarısı",
            f"{backend.error_msg}\n\nİzni verdikten sonra uygulamayı yeniden başlatın.",
        )

    sys.exit(app.exec())


if __name__ == "__main__":
    main()