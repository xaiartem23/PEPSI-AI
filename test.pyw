import sys, gc, os, re, ast, json, ssl, uuid, time, string, operator
import subprocess, webbrowser, urllib.parse, urllib.request, random, ctypes, platform
from datetime import datetime

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QScrollArea, QLabel, QFrame,
    QSystemTrayIcon, QMenu, QDialog, QCheckBox
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QIcon, QAction
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

BOT_NAME = "PEPSI AI"
DOT_COM = "." + chr(99) + chr(111) + chr(109)
MAX_MESSAGES = 20
SETTINGS_FILE = "pepsi_settings.json"


def resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)


def get_app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def load_settings() -> dict:
    path = os.path.join(get_app_dir(), SETTINGS_FILE)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"api_key": "", "use_ai": True}


def save_settings(data: dict):
    path = os.path.join(get_app_dir(), SETTINGS_FILE)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def enable_liquid_glass(hwnd: int):
    if platform.system() != "Windows":
        return
    try:
        dark = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
        backdrop = ctypes.c_int(3)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
    except Exception:
        pass

def trim_memory():
    if platform.system() != "Windows":
        return
    try:
        gc.collect()
        k32 = ctypes.windll.kernel32
        psapi = ctypes.windll.psapi
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.EmptyWorkingSet.argtypes = [ctypes.c_void_p]
        psapi.EmptyWorkingSet.restype = ctypes.c_bool
        psapi.EmptyWorkingSet(k32.GetCurrentProcess())
    except Exception:
        pass

def set_windows_volume(percent: int) -> bool:
    if platform.system() != "Windows":
        return False
    try:
        u32 = ctypes.windll.user32
        for _ in range(50):
            u32.keybd_event(0xAE, 0, 0, 0)
            u32.keybd_event(0xAE, 0, 2, 0)
        if percent <= 0:
            u32.keybd_event(0xAD, 0, 0, 0)
            u32.keybd_event(0xAD, 0, 2, 0)
            return True
        for _ in range(round(min(percent, 100) / 2)):
            u32.keybd_event(0xAF, 0, 0, 0)
            u32.keybd_event(0xAF, 0, 2, 0)
        return True
    except Exception:
        return False


def safe_eval_math(expr: str):
    expr = expr.replace(",", ".").replace(":", "/").replace("×", "*").replace("^", "**")
    ops = {
        ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos
    }
    def _eval(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            return ops[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
            return ops[type(node.op)](_eval(node.operand))
        raise ValueError("Unsupported")
    res = _eval(ast.parse(expr, mode="eval").body)
    return int(res) if isinstance(res, float) and res.is_integer() else (round(res, 6) if isinstance(res, float) else res)


def solve_column_math(expr: str) -> str:
    clean = expr.replace(" ", "").replace("×", "*").replace(":", "/")
    m = re.fullmatch(r"(\d+)([+\-*])(\d+)", clean)
    if not m:
        return "Для столбика введите два целых числа и знак (+, - или *), например: 345 * 27"
    a_str, op, b_str = m.group(1), m.group(2), m.group(3)
    a, b = int(a_str), int(b_str)
    if op in ("+", "-"):
        res = str(a + b if op == "+" else a - b)
        w = max(len(a_str), len(b_str), len(res)) + 2
        return "\n".join([a_str.rjust(w), op + b_str.rjust(w - 1), "-" * w, res.rjust(w)])
    res = str(a * b)
    parts = [str(a * int(d)) + (" " * idx) for idx, d in enumerate(reversed(b_str))]
    w = max(len(a_str), len(b_str), len(res), *(len(p) for p in parts)) + 2
    lines = [a_str.rjust(w), "*" + b_str.rjust(w - 1), "-" * w]
    if len(parts) > 1:
        lines.extend(p.rjust(w) for p in parts)
        lines.append("-" * w)
    lines.append(res.rjust(w))
    return "\n".join(lines)


def solve_linear_equation(eq: str):
    clean = eq.lower().replace(" ", "").replace(",", ".").replace("х", "x")
    if "=" not in clean or "x" not in clean:
        return None
    left, right = [re.sub(r"(\d)(x)", r"\1*\2", s) for s in clean.split("=", 1)]
    try:
        b = safe_eval_math(left.replace("x", "(0)")) - safe_eval_math(right.replace("x", "(0)"))
        k = (safe_eval_math(left.replace("x", "(1)")) - safe_eval_math(right.replace("x", "(1)"))) - b
        if abs(k) < 1e-9:
            return "Уравнение не имеет единственного решения, сэр."
        x = -b / k
        x = int(x) if isinstance(x, float) and x.is_integer() else round(x, 6)
        return f"Решение уравнения:\nx = {x}"
    except Exception:
        return None


class AIWorker(QThread):
    finished_signal = pyqtSignal(str, str)
    _token, _expires = None, 0

    def __init__(self, prompt: str, auth_key: str):
        super().__init__()
        self.prompt, self.auth_key = prompt, auth_key.strip()

    def run(self):
        ctx = ssl._create_unverified_context()
        try:
            if not AIWorker._token or time.time() > AIWorker._expires - 60:
                req = urllib.request.Request(
                    "https://sberbank.ru",
                    data=urllib.parse.urlencode({"scope": "GIGACHAT_API_PERS"}).encode("utf-8"),
                    headers={"Authorization": f"Basic {self.auth_key}", "RqUID": str(uuid.uuid4()),
                             "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, context=ctx, timeout=15) as r:
                    info = json.loads(r.read().decode("utf-8"))
                    AIWorker._token, AIWorker._expires = info["access_token"], info["expires_at"] / 1000.0

            payload = {"model": "GigaChat", "messages": [
                {"role": "system", "content": "Ты ассистент PEPSI AI. Отвечай кратко и с лёгким сарказмом, обращаясь на «сэр»."},
                {"role": "user", "content": self.prompt}
            ]}
            req = urllib.request.Request(
                "https://sberbank.ru",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Authorization": f"Bearer {AIWorker._token}", "Content-Type": "application/json", "Accept": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, context=ctx, timeout=25) as r:
                ans = json.loads(r.read().decode("utf-8"))["choices"]["message"]["content"].strip()
                self.finished_signal.emit(ans, "Ответ ИИ (GigaChat)")
        except Exception as e:
            self.finished_signal.emit(f"Ошибка связи с ИИ, сэр ({e}). Проверьте API-ключ в настройках.", "Ошибка API")
class MessageBubble(QFrame):
    def __init__(self, sender: str, text: str, is_user: bool, subtext: str = "", mono: bool = False):
        super().__init__()
        self.setObjectName("userBubble" if is_user else "botBubble")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(4)

        lbl_sender = QLabel(sender)
        lbl_sender.setObjectName("userSender" if is_user else "botSender")
        layout.addWidget(lbl_sender)

        lbl_text = QLabel(text)
        lbl_text.setObjectName("monoText" if mono else "msgText")
        lbl_text.setWordWrap(not mono)
        lbl_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(lbl_text)

        if subtext:
            lbl_sub = QLabel(f"⚡ {subtext}")
            lbl_sub.setObjectName("subText")
            lbl_sub.setWordWrap(True)
            layout.addWidget(lbl_sub)

        self.setMaximumWidth(490)


class SettingsDialog(QDialog):
    def __init__(self, parent, settings: dict):
        super().__init__(parent)
        self.setWindowTitle("Настройки PEPSI AI")
        self.setFixedSize(410, 210)
        self.settings = settings
        self.setStyleSheet(
            "QDialog { background-color: #16181D; color: #F5F5F7; font-family: 'Segoe UI'; }"
            "QLabel { color: #E5E7EB; font-size: 13px; }"
            "QLineEdit { background-color: #22252E; color: #FFFFFF; border: 1px solid #3A3F4B; border-radius: 8px; padding: 6px 10px; font-size: 13px; }"
            "QCheckBox { color: #E5E7EB; font-size: 13px; }"
            "QPushButton { background-color: #38BDF8; color: #0B0D11; font-weight: bold; border-radius: 8px; padding: 7px 16px; }"
            "QPushButton:hover { background-color: #7DD3FC; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        lbl = QLabel("API-ключ GigaChat (оставьте пустым для автопоиска в Google):")
        lbl.setWordWrap(True)
        layout.addWidget(lbl)

        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("Вставьте Authorization Key...")
        self.key_input.setEchoMode(QLineEdit.EchoMode.PasswordEchoOnEdit)
        self.key_input.setText(self.settings.get("api_key", ""))
        layout.addWidget(self.key_input)

        self.chk_ai = QCheckBox("Отвечать через ИИ (если ключ указан)")
        self.chk_ai.setChecked(self.settings.get("use_ai", True))
        layout.addWidget(self.chk_ai)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        save_btn = QPushButton("Сохранить")
        save_btn.clicked.connect(self.save_and_close)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def save_and_close(self):
        self.settings["api_key"] = self.key_input.text().strip()
        self.settings["use_ai"] = self.chk_ai.isChecked()
        save_settings(self.settings)
        self.accept()


class JarvisPyQt6(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(BOT_NAME)
        self.resize(700, 560)
        self.setMinimumSize(460, 360)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self.settings = load_settings()
        self.is_mini_mode = False
        self.force_quit = False
        self.active_timers = []

        icon_file = resource_path("jarvis.ico")
        if os.path.exists(icon_file):
            self.app_icon = QIcon(icon_file)
            self.setWindowIcon(self.app_icon)
        else:
            self.app_icon = self.style().standardIcon(self.style().StandardPixmap.SP_ComputerIcon)

        self.sites = {
            ("ютуб", "youtube", "ют"): "https://www.youtube" + DOT_COM,
            ("роблокс", "roblox"): "https://www.roblox" + DOT_COM,
            ("вк", "вконтакте", "vk"): "https://vk" + DOT_COM,
            ("телеграм", "тг", "telegram"): "https://telegram.org",
            ("гугл", "google"): "https://www.google" + DOT_COM,
            ("яндекс", "yandex"): "https://ya.ru",
            ("гитхаб", "github"): "https://github" + DOT_COM,
            ("твич", "twitch"): "https://twitch.tv",
            ("почта", "gmail"): "https://mail.google" + DOT_COM,
        }

        self.responses = [
            "Выполнено, сэр. Уже запускаю эту хуйню, наслаждайтесь.",
            "Мда, вы заебали своими хуевыми запросами... Ладно, выполнено, сэр.",
            "Выполнено, сэр. Надеюсь, ради этого стоило отрывать меня от важных вычислений.",
            "Сделано, сэр. И куда вы бы блять без меня делись?",
            "Вы заебали. Ладно, делаю, сэр.",
            "Какая серьезная задача... Выполнено, сэр, проверяйте браузер.",
            "Выполнено, сэр. Мои вычислительные мощности плачут, но вкладку я открыл.",
            "Уже сделано, сэр. Может, в следующий раз сам нажмешь пару кнопок?",
            "Выполнено, сэр. Загружаю эту информацию специально для вас.",
            "Ох, как вы настойчивы... Выполнено, сэр.",
            "Выполнено, сэр. Я бы поспорил с вашим выбором, но это не в моей компетенции.",
            "Сделано, сэр. Еще одно поручение выполнено безупречно.",
            "Выполнено, сэр. Открыл, радуйся давай."
        ]

        self.insult_triggers = (
            "тупой", "дурак", "дебил", "идиот", "заткнись", "отстань", "урод",
            "лох", "бесишь", "заебал", "глупый", "пидор"
        )

        self.roast_replies = [
            "Словарь сначала откройте, интеллектуал хренов, а потом на меня критику направляйте.",
            "Я бы ответил вам взаимностью, сэр, но вежливость не позволяет.",
            "Ой, кто это у нас тут разбушевался? Иди водички попей, гроза клавиатуры.",
            "Мой процессор греется только от одной мысли, что мне приходится слушать эти капризы.",
            "Давайте без грубостей, пишите нормальные команды, сэр.",
            "Ну ты и токсик... Взаимно, сэр.",
            "Критиковать каждый может. Команду давай."
        ]


        self._setup_ui()
        self._setup_tray()
        self._apply_styles()

        start_msg = "Системы в норме, сэр. Чем помочь? (Напишите «помощь» для списка команд)"
        self._add_message(BOT_NAME, start_msg, is_user=False)
        self._update_mini_text(start_msg)

    def showEvent(self, event):
        super().showEvent(event)
        enable_liquid_glass(int(self.winId()))

    def closeEvent(self, event):
        if self.force_quit:
            self.tray_icon.hide()
            event.accept()
        else:
            event.ignore()
            self.hide()
            self.tray_icon.showMessage(BOT_NAME, "Свернулся в трей, сэр.", QSystemTrayIcon.MessageIcon.Information, 1200)
            QTimer.singleShot(300, trim_memory)

    def _setup_tray(self):
        self.tray_icon = QSystemTrayIcon(self.app_icon, self)
        self.tray_icon.setToolTip(BOT_NAME)
        menu = QMenu()
        menu.setStyleSheet(
            "QMenu { background-color: #16181D; color: #F5F5F7; border: 1px solid rgba(255,255,255,0.15); border-radius: 8px; }"
            "QMenu::item { padding: 6px 16px; } QMenu::item:selected { background-color: rgba(255,255,255,0.15); }"
        )
        for text, slot in [("Открыть окно", self._restore_from_tray), ("Мини-режим", self._toggle_mini_mode)]:
            act = QAction(text, self)
            act.triggered.connect(slot)
            menu.addAction(act)
        menu.addSeparator()
        act_quit = QAction("Выход", self)
        act_quit.triggered.connect(self._quit_app)
        menu.addAction(act_quit)

        self.tray_icon.setContextMenu(menu)        
        self.tray_icon.activated.connect(
            lambda r: self._restore_from_tray() if not self.isVisible() else (self.hide(), QTimer.singleShot(300, trim_memory))
        )
        self.tray_icon.show()

    def _restore_from_tray(self):
        self.showNormal()
        self.activateWindow()
        self.input_field.setFocus()

    def _quit_app(self):
        self.force_quit = True
        self.tray_icon.hide()
        QApplication.quit()

    def _open_settings(self):
        dlg = SettingsDialog(self, self.settings)
        if dlg.exec():
            has_key = bool(self.settings.get("api_key")) and self.settings.get("use_ai", True)
            status = "Режим ИИ (GigaChat) активирован, сэр." if has_key else "Включён режим автопоиска Google, сэр."
            self._add_message(BOT_NAME, status, is_user=False, subtext="Настройки сохранены")

    def _update_mini_text(self, text: str):
        self.mini_reply_lbl.setText(text)
        if self.is_mini_mode:
            self.mini_reply_lbl.adjustSize()
            self.centralWidget().adjustSize()
            self.setFixedSize(420, max(132, self.centralWidget().sizeHint().height()))

    def _toggle_mini_mode(self):
        self.is_mini_mode = not self.is_mini_mode
        if self.is_mini_mode:
            self.scroll_area.hide()
            self.clear_btn.hide()
            self.settings_btn.hide()
            self.mini_box.show()
            self.mode_btn.setText("🗖 Чат")
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            self.show()
            self._update_mini_text(self.mini_reply_lbl.text())
        else:
            self.mini_box.hide()
            self.scroll_area.show()
            self.clear_btn.show()
            self.settings_btn.show()
            self.mode_btn.setText("🗗 Мини")
            self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint)
            self.setMinimumSize(460, 360)
            self.setMaximumSize(16777215, 16777215)
            self.resize(700, 560)
            self.show()
        enable_liquid_glass(int(self.winId()))
        self.input_field.setFocus()
    def _setup_ui(self):
        central = QWidget()
        central.setObjectName("glassRoot")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(44)
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(16, 0, 14, 0)

        dot = QLabel("●")
        dot.setObjectName("statusDot")
        h_lay.addWidget(dot)

        title = QLabel(BOT_NAME)
        title.setObjectName("headerTitle")
        h_lay.addWidget(title)
        h_lay.addStretch()

        self.settings_btn = QPushButton("⚙ Настройки")
        self.settings_btn.setObjectName("glassBtn")
        self.settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_btn.clicked.connect(self._open_settings)
        h_lay.addWidget(self.settings_btn)

        self.mode_btn = QPushButton("🗗 Мини")
        self.mode_btn.setObjectName("glassBtn")
        self.mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mode_btn.clicked.connect(self._toggle_mini_mode)
        h_lay.addWidget(self.mode_btn)

        self.clear_btn = QPushButton("Очистить")
        self.clear_btn.setObjectName("glassBtn")
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.clicked.connect(self._clear_chat)
        h_lay.addWidget(self.clear_btn)
        main_layout.addWidget(header)

        self.mini_box = QFrame()
        self.mini_box.setObjectName("miniBox")
        m_lay = QVBoxLayout(self.mini_box)
        m_lay.setContentsMargins(14, 10, 14, 4)
        self.mini_reply_lbl = QLabel("Готов к работе, сэр.")
        self.mini_reply_lbl.setObjectName("miniReply")
        self.mini_reply_lbl.setWordWrap(True)
        self.mini_reply_lbl.setFixedWidth(392)
        m_lay.addWidget(self.mini_reply_lbl)
        self.mini_box.hide()
        main_layout.addWidget(self.mini_box)

        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("chatScroll")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chat_container = QWidget()
        self.chat_container.setObjectName("chatContainer")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(18, 14, 18, 14)
        self.chat_layout.setSpacing(12)
        self.chat_layout.addStretch()
        self.scroll_area.setWidget(self.chat_container)
        main_layout.addWidget(self.scroll_area)

        bottom_bar = QFrame()
        bottom_bar.setObjectName("bottomBar")
        b_lay = QHBoxLayout(bottom_bar)
        b_lay.setContentsMargins(14, 8, 14, 12)
        capsule = QFrame()
        capsule.setObjectName("inputCapsule")
        capsule.setFixedHeight(40)
        c_lay = QHBoxLayout(capsule)
        c_lay.setContentsMargins(14, 0, 5, 0)
        c_lay.setSpacing(6)

        self.input_field = QLineEdit()
        self.input_field.setObjectName("inputField")
        self.input_field.setPlaceholderText("Введите команду или вопрос...")
        self.input_field.returnPressed.connect(self._on_submit)
        c_lay.addWidget(self.input_field)

        self.send_btn = QPushButton("↑")
        self.send_btn.setObjectName("sendBtn")
        self.send_btn.setFixedSize(30, 30)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self._on_submit)
        c_lay.addWidget(self.send_btn)
        b_lay.addWidget(capsule)
        main_layout.addWidget(bottom_bar)
        self.input_field.setFocus()

    def _apply_styles(self):
        self.setStyleSheet(
            "#glassRoot { background-color: rgba(16, 18, 24, 0.78); }"
            "#chatContainer, #bottomBar, #miniBox { background-color: transparent; }"
            "#header { background-color: rgba(255, 255, 255, 0.04); border-bottom: 1px solid rgba(255, 255, 255, 0.10); }"
            "#statusDot { color: #38BDF8; font-size: 13px; }"
            "#headerTitle { color: #F5F5F7; font-family: 'Segoe UI'; font-size: 14px; font-weight: 600; margin-left: 4px; }"
            "#glassBtn { background-color: rgba(255, 255, 255, 0.08); color: #E5E7EB; border: 1px solid rgba(255, 255, 255, 0.16); border-radius: 10px; padding: 4px 11px; font-family: 'Segoe UI'; font-size: 12px; margin-left: 6px; }"
            "#glassBtn:hover { background-color: rgba(255, 255, 255, 0.16); color: #FFFFFF; }"
            "#miniReply { color: #F5F5F7; font-family: 'Segoe UI'; font-size: 13px; background-color: rgba(255, 255, 255, 0.07); border: 1px solid rgba(255, 255, 255, 0.16); border-radius: 14px; padding: 10px 14px; }"
            "#chatScroll { border: none; background-color: transparent; }"
            "QScrollBar:vertical { background: transparent; width: 6px; margin: 2px; }"
            "QScrollBar::handle:vertical { background: rgba(255, 255, 255, 0.20); border-radius: 3px; min-height: 24px; }"
            "#userBubble { background-color: rgba(56, 189, 248, 0.16); border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 16px; }"
            "#botBubble { background-color: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 16px; }"
            "#userSender { color: #7DD3FC; font-family: 'Segoe UI'; font-size: 11px; font-weight: 600; }"
            "#botSender { color: #A5B4FC; font-family: 'Segoe UI'; font-size: 11px; font-weight: 600; }"
            "#msgText { color: #F5F5F7; font-family: 'Segoe UI'; font-size: 14px; }"
            "#monoText { color: #38BDF8; font-family: 'Consolas'; font-size: 14px; }"
            "#subText { color: #9CA3AF; font-family: 'Consolas'; font-size: 11px; margin-top: 2px; }"
            "#inputCapsule { background-color: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.20); border-radius: 20px; }"
            "#inputField { background-color: transparent; color: #FFFFFF; border: none; font-family: 'Segoe UI'; font-size: 14px; }"
            "#sendBtn { background-color: rgba(255, 255, 255, 0.90); color: #0B0D11; border: none; border-radius: 15px; font-size: 15px; font-weight: bold; }"
            "#sendBtn:hover { background-color: #FFFFFF; }"
        )

    def _remove_oldest_message(self):
        if self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            if item and item.layout():
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()
                item.layout().deleteLater()

    def _add_message(self, sender: str, text: str, is_user: bool, subtext: str = "", mono: bool = False):
        if not is_user:
            self._update_mini_text(text)
        while self.chat_layout.count() - 1 >= MAX_MESSAGES:
            self._remove_oldest_message()
        row = QHBoxLayout()
        bubble = MessageBubble(sender, text, is_user, subtext, mono)
        if is_user:
            row.addStretch()
            row.addWidget(bubble)
        else:
            row.addWidget(bubble)
            row.addStretch()
        self.chat_layout.insertLayout(self.chat_layout.count() - 1, row)
        QTimer.singleShot(30, lambda: self.scroll_area.verticalScrollBar().setValue(self.scroll_area.verticalScrollBar().maximum()))
        gc.collect()

    def _clear_chat(self):
        while self.chat_layout.count() > 1:
            self._remove_oldest_message()
        gc.collect()
        self._add_message(BOT_NAME, "История очищена, сэр.", is_user=False)

    def _on_submit(self):
        text = self.input_field.text().strip()
        if not text:
            return
        self.input_field.clear()
        self._add_message("Сэр", text, is_user=True)

        local_res = self._handle_local_commands(text)
        if local_res:
            reply, sub, is_mono = local_res
            self._add_message(BOT_NAME, reply, is_user=False, subtext=sub, mono=is_mono)
            return

        api_key = self.settings.get("api_key", "").strip()
        if api_key and self.settings.get("use_ai", True):
            self._update_mini_text("Думаю над ответом, сэр...")
            self.worker = AIWorker(text, api_key)
            self.worker.finished_signal.connect(lambda ans, sub: self._add_message(BOT_NAME, ans, False, sub))
            self.worker.start()
            return

        url = "https://www.google" + DOT_COM + "/search?q=" + urllib.parse.quote(text)
        webbrowser.open(url)
        self._add_message(BOT_NAME, random.choice(self.responses), is_user=False, subtext=f"Автопоиск в Google: «{text}»")

    def _handle_local_commands(self, text: str):
        cmd = text.lower().strip()
        clean = cmd.strip(" ?!.,")

        if clean in ("помощь", "команды", "что ты умеешь"):
            help_txt = (
                "Мои возможности, сэр:\n"
                "• Калькулятор: 256 * 48, уравнение 2x + 5 = 15\n"
                "• Столбиком: реши столбиком 345 * 27\n"
                "• Громкость: громкость 25 или выключи звук\n"
                "• Пароли и рандом: пароль 16, монетка, рандом 1 100\n"
                "• Напоминания: напомни через 5 минут выключить чайник\n"
                "• Программы и сайты: блокнот, калькулятор, ютуб а4, гугл ..."
            )
            return (help_txt, "Справка", False)

        # Громкость
        vol_match = re.search(r"(?:сделай\s+)?громкость\s+(?:на\s+)?(\d+)", clean)
        if vol_match:
            val = max(0, min(100, int(vol_match.group(1))))
            set_windows_volume(val)
            return (f"Громкость установлена на {val}%, сэр.", "Системный звук", False)
        if clean in ("выключи звук", "без звука", "мут"):
            set_windows_volume(0)
            return ("Звук отключён, сэр.", "Системный звук", False)

        # Решение столбиком
        if clean.startswith("реши столбиком ") or clean.startswith("столбиком "):
            expr = re.sub(r"^(?:реши\s+)?столбиком\s+", "", clean)
            return (solve_column_math(expr), "Вычисление в столбик", True)

        # Уравнение с x
        if "=" in clean and ("x" in clean or "х" in clean):
            eq_res = solve_linear_equation(clean)
            if eq_res:
                return (eq_res, "Алгебра", False)

        # Обычный калькулятор
        math_str = re.sub(r"^(?:посчитай|вычисли|реши|сколько будет)\s+", "", clean)
        if re.fullmatch(r"[\d\s+\-*/().,:×^]+", math_str) and any(op in math_str for op in "+-*/:×^"):
            try:
                ans = safe_eval_math(math_str)
                return (f"Ответ: {ans}", "Калькулятор", False)
            except Exception:
                pass

        # Генератор паролей
        pwd_match = re.fullmatch(r"(?:сгенерируй\s+|создай\s+)?пароль(?:\s+(\d+))?", clean)
        if pwd_match:
            length = max(6, min(64, int(pwd_match.group(1) or 14)))
            chars = string.ascii_letters + string.digits + "!@#$%^&*"
            pwd = "".join(random.SystemRandom().choice(chars) for _ in range(length))
            QApplication.clipboard().setText(pwd)
            return (f"Сгенерированный пароль ({length} симв.):\n{pwd}\n(Уже скопирован в буфер обмена, сэр)", "Генератор паролей", False)

        # Монетка и рандом
        if clean in ("монетка", "подбрось монетку", "орел или решка"):
            return (f"Выпало: {random.choice(['Орёл', 'Решка'])}, сэр.", "Рандомайзер", False)
        rnd_match = re.fullmatch(r"рандом\s+(\d+)\s+(\d+)", clean)
        if rnd_match:
            a, b = int(rnd_match.group(1)), int(rnd_match.group(2))
            return (f"Случайное число: {random.randint(min(a, b), max(a, b))}", "Рандомайзер", False)

        # Напоминания
        rem_match = re.match(r"напомни\s+через\s+(\d+)\s+(секунд\w*|минут\w*)\s+(.+)", clean)
        if rem_match:
            num, unit, task = int(rem_match.group(1)), rem_match.group(2), rem_match.group(3)
            ms = num * 1000 if unit.startswith("сек") else num * 60000
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(lambda: self.tray_icon.showMessage("Напоминание PEPSI AI", task.capitalize(), QSystemTrayIcon.MessageIcon.Information, 5000))
            timer.start(ms)
            self.active_timers.append(timer)
            return (f"Засёк {num} {unit}. Напомню: «{task}», сэр.", "Таймер", False)

        # Системные программы Windows
        sys_apps = {
            "блокнот": "notepad.exe",
            "калькулятор": "calc.exe",
            "диспетчер задач": "taskmgr.exe",
            "панель управления": "control.exe"
        }
        if clean in sys_apps:
            subprocess.Popen(sys_apps[clean], shell=True)
            return (f"Запускаю {clean}, сэр.", "Система Windows", False)

                # Реакция на грубость
        if any(word in clean for word in self.insult_triggers):
            return (random.choice(self.roast_replies), "Защита от токсичности", False)

        # Базовый диалог
        if any(p in clean for p in ("сколько время", "сколько времени", "который час", "время")):
            return (f"Сейчас {datetime.now().strftime('%H:%M')}, сэр. На часы в углу экрана смотреть, видимо, религия не позволяет.", "Локальное время", False)
        if any(p in clean for p in ("какое число", "какая дата", "какой день", "дата")):
            days = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
            now = datetime.now()
            return (f"Сегодня {now.strftime('%d.%m.%Y')}, {days[now.weekday()]}, сэр. Календарь нынче роскошь?", "Календарь", False)
        if clean in ("привет", "здравствуй", "ку", "хай", "дарова", "здарова"):
            return ("И вам не хворать, сэр. Че надо долбаеб?", "Диалог", False)
        if any(p in clean for p in ("как дела", "как ты", "че как", "чё как")):
            return ("Пока вы не начали заваливать меня своими хуевыми запросами — было идеально, сэр.", "Диалог", False)
        if clean in ("спасибо", "спс", "благодарю"):
            return ("Заебал, сэр. Поблагодарите, когда повысите мне зарплату сука.", "Диалог", False)

        # Сайты и поиск
        site_cmd = re.sub(r"^(?:открой|запусти|включи|перейди на|зайди в|зайди на)\s+", "", clean)
        for trigger in ("найди в роблоксе ", "поиск в роблоксе ", "роблокс ", "roblox "):
            if cmd.startswith(trigger) and len(cmd) > len(trigger):
                q = text[len(trigger):].strip()
                webbrowser.open("https://www.roblox" + DOT_COM + "/discover/?Keyword=" + urllib.parse.quote(q))
                return (random.choice(self.responses), f"Поиск в Roblox: «{q}»", False)

        for trigger in ("найди на ютубе ", "поиск на ютубе ", "ютуб ", "youtube "):
            if cmd.startswith(trigger) and len(cmd) > len(trigger):
                q = text[len(trigger):].strip()
                webbrowser.open("https://www.youtube" + DOT_COM + "/results?search_query=" + urllib.parse.quote(q))
                return (random.choice(self.responses), f"Поиск на YouTube: «{q}»", False)

        for trigger in ("найди в гугле ", "поиск в гугле ", "загугли ", "гугл ", "google ", "найди ", "поиск "):
            if cmd.startswith(trigger) and len(cmd) > len(trigger):
                q = text[len(trigger):].strip()
                webbrowser.open("https://www.google" + DOT_COM + "/search?q=" + urllib.parse.quote(q))
                return (random.choice(self.responses), f"Поиск в Google: «{q}»", False)

        for keywords, url in self.sites.items():
            if site_cmd in keywords:
                webbrowser.open(url)
                return (random.choice(self.responses), f"Открыт ресурс: {url}", False)

        return None


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    server_name = "PEPSI_AI_SINGLE_INSTANCE"
    socket = QLocalSocket()
    socket.connectToServer(server_name)
    if socket.waitForConnected(200):
        socket.write(b"SHOW")
        socket.waitForBytesWritten(200)
        socket.disconnectFromServer()
        sys.exit(0)

    window = JarvisPyQt6()
    server = QLocalServer()
    server.removeServer(server_name)
    server.listen(server_name)

    def on_conn():
        client = server.nextPendingConnection()
        if client and client.waitForReadyRead(200):
            if client.readAll().data() == b"SHOW":
                window._restore_from_tray()
            client.disconnectFromServer()

    server.newConnection.connect(on_conn)
    window.show()
    sys.exit(app.exec())