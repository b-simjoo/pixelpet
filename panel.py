"""The settings window: pranks with their amounts, habits, and the cat's looks."""
from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (QCheckBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QTabWidget,
                             QVBoxLayout, QWidget)

import sprites
import system
from customize import Customize
from feud import PAUSE
from mischief import AMOUNTS
from play import INVITE

NAMES = ("خیلی کم", "کم", "معمولی", "زیاد", "خیلی زیاد")
PRANKS = [
    ("roam", "آزادانه همه جای صفحه بره", None),
    ("push", "پنجره‌ها رو هل بده", None),
    ("tug", "پنجره‌ها رو با دندون بکشه", (50, 130)),
    ("shrink", "پنجره‌های بزرگ‌شده رو کوچیک کنه", (120, 300)),
    ("elements", "با دکمه‌ها و المان‌ها بازی کنه", (40, 110)),
    ("typing", "موقع تایپ جلوی متن وایسه", (90, 240)),
    ("eat", "گاهی یه کلمه رو بخوره (پاک کنه)", (180, 420)),
    ("clutter", "وقتی نیستم همه‌جا رو پر از اسباب‌بازی کنه", None),
]
ANIMALS = [
    ("cat", "گربه", False),
    ("dog", "سگ", False),
    ("mouse", "موش", False),
    ("fight", "با هم دعوا کنن", PAUSE),
]
HABITS = [
    ("hunt", "شکار موس", None),
    ("magic", "قدرت جادویی (پورتال)", (90, 240)),
    ("web", "زندگی توی صفحه‌های وب (با افزونه‌ی فایرفاکس)", False),
    ("music", "هد زدن و رقصیدن با آهنگ", False),
]
GAMES = [
    ("tricks", "با کلیک و موس من شیرین‌کاری کنه", False),
    ("greet", "وقتی برمی‌گردم بیاد استقبالم", False),
    ("invite", "گاهی خودش توپ بیاره که بازی کنیم", INVITE),
]
SOUNDS = [
    ("purr", "وقتی نازش می‌کنم خرخر کنه", False),
    ("meow", "میو میو و صداهای دیگه", False),
]
GAMES_NOTE = ("توپ و ماهی توی منوی گربه‌ن: بگیر، پرت کن، گربه می‌ره دنبالش. کلیک راست پسش می‌گیره.\n"
              "روی گربه دوبار کلیک کن، یا موس رو چند دور دورش بچرخون…")
DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def pace(span, amount):
    """(from, to) seconds between two pranks, in words."""
    a, b = (s / amount for s in span)
    if b < 100:
        text = f"هر {round(a / 5) * 5 or 5} تا {round(b / 5) * 5} ثانیه"
    else:
        a, b = max(1, round(a / 60)), round(b / 60)
        text = f"هر {a} تا {b} دقیقه" if a != b else f"هر {a} دقیقه"
    return text.translate(DIGITS)


class Panel(QWidget):
    def __init__(self, pet):
        super().__init__()
        self.pet = pet
        self.setWindowTitle("تنظیمات گربه")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.boxes, self.sliders, self.labels = {}, {}, {}

        animals = self.page(ANIMALS, "سگ با گربه دعوا داره و گربه دنبال موشه، پس بدون گربه دعوایی نیست.\nخونه، پورتال و شیطنت‌ها کار گربه‌ست؛ فقط آزاد راه رفتن برای همه‌ست.")
        for kind in ("cat", "dog", "mouse"):
            self.boxes[kind].setIconSize(QSize(52, 52))
        self.show_faces()
        pranks = self.page(PRANKS, "وقتی یه برنامه تمام‌صفحه‌ست، هیچ‌کدوم اجرا نمی‌شن.")
        self.wish, allow = QLabel(), QPushButton("گرفتن اجازه")
        allow.setVisible(system.CAN_ASK)
        allow.clicked.connect(system.ask_permission)
        self.wish_row = QWidget()
        row = QHBoxLayout(self.wish_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.wish, 1)
        row.addWidget(allow)
        pranks.layout().addWidget(self.wish_row, len(PRANKS) + 1, 0, 1, 4)
        self.show_wish()
        QTimer(self, interval=1000, timeout=self.show_wish).start()
        games = self.page(GAMES, GAMES_NOTE)
        habits = self.page(HABITS)
        sounds = self.page(SOUNDS, "فقط جواب کارهای خودته، و وقتی یه برنامه تمام‌صفحه‌ست ساکته.")
        row = QHBoxLayout()
        self.volume, self.percent = QSlider(Qt.Orientation.Horizontal, minimum=0, maximum=100, pageStep=10), QLabel()
        self.volume.setMinimumWidth(220)
        self.volume.setAccessibleName("بلندی صدا")
        self.volume.setValue(pet.settings["volume"])
        self.volume.setEnabled("meow" not in system.MISSING)
        self.percent.setMinimumWidth(50)
        self.settled = QTimer(self, singleShot=True, interval=250, timeout=self.try_volume)
        self.volume.valueChanged.connect(lambda _: (self.show_volume(), self.settled.start()))
        self.show_volume()
        for w in (QLabel("بلندی صدا"), self.volume, self.percent):
            row.addWidget(w)
        row.addStretch(1)
        sounds.layout().addLayout(row, len(SOUNDS) + 1, 0, 1, 4)
        auto = QCheckBox("اجرای خودکار بعد از ورود")
        auto.setChecked(system.autostart_on())
        auto.toggled.connect(system.set_autostart)
        habits.layout().addWidget(auto, len(HABITS), 0)

        self.looks = Customize(pet.settings["look"], lambda look: (pet.new_look(look), self.show_faces()))
        self.tabs = QTabWidget()
        for page, name in ((animals, "حیوون‌ها"), (pranks, "شیطنت‌ها"), (games, "بازی‌ها"), (habits, "عادت‌ها"), (sounds, "صدا"), (self.looks, "ظاهر")):
            self.tabs.addTab(page, name)

        done = QPushButton("بستن")
        done.clicked.connect(self.close)
        bottom = QHBoxLayout()
        bottom.addWidget(QLabel("تغییرها همون لحظه ذخیره می‌شن"), 1)
        bottom.addWidget(done)
        box = QVBoxLayout(self)
        box.addWidget(self.tabs)
        box.addLayout(bottom)

    def page(self, rows, note=None):
        page = QWidget()
        grid = QGridLayout(page)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(1, 1)
        for i, (key, text, span) in enumerate(rows):
            box = self.boxes[key] = QCheckBox(text)
            box.setChecked(self.pet.settings[key])
            grid.addWidget(box, i, 0)
            if span is not False:
                bar = self.sliders[key] = QSlider(Qt.Orientation.Horizontal, minimum=1, maximum=5, pageStep=1)
                bar.setTickPosition(QSlider.TickPosition.TicksBelow)
                bar.setMinimumWidth(170)
                bar.setAccessibleName(text)
                bar.setValue(self.pet.settings["levels"].get(key, 3))
                bar.setEnabled(box.isChecked())
                label = self.labels[key] = QLabel()
                label.setMinimumWidth(190)
                grid.addWidget(bar, i, 1)
                grid.addWidget(label, i, 2)
                self.describe(key, span)
                bar.valueChanged.connect(lambda v, k=key, s=span: (self.pet.set_level(k, v), self.describe(k, s)))
                box.toggled.connect(bar.setEnabled)
                box.toggled.connect(label.setEnabled)
                label.setEnabled(box.isChecked())
            box.toggled.connect(lambda on, k=key: self.pet.change(k, on))
            if key in system.MISSING:
                for w in (box, self.sliders.get(key), self.labels.get(key)):
                    if w:
                        w.setEnabled(False)
            if key in system.NOTES:
                grid.addWidget(QLabel(system.NOTES[key]), i, 2 if span is False else 3)
        if note:
            grid.addWidget(QLabel(note), len(rows), 0, 1, 3)
        grid.setRowStretch(len(rows) + 2, 1)
        return page

    def show_volume(self):
        self.percent.setText(f"{self.volume.value()}٪".translate(DIGITS))

    def try_volume(self):
        """Saved once the slider rests, with a mew to hear how loud it is now."""
        self.pet.save("volume", self.volume.value())
        self.pet.cry("mew")

    def show_wish(self):
        """What the system still has to allow, if anything that is switched on needs it."""
        wish = system.permission()
        self.wish.setText(wish or "")
        self.wish_row.setVisible(bool(wish))

    def show_faces(self):
        for kind in ("cat", "dog", "mouse"):
            self.boxes[kind].setIcon(QIcon(QPixmap.fromImage(sprites.animal(kind, "sit").scaled(52, 52))))

    def describe(self, key, span):
        level = self.sliders[key].value()
        text = NAMES[level - 1]
        if key == "clutter":
            text += f" ({self.pet.brain.capacity()} تا)".translate(DIGITS)
        elif span:
            text += f" ({pace(span, AMOUNTS[level - 1])})"
        self.labels[key].setText(text)
