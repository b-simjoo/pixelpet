"""The settings window: pages on the left, one row per setting. Everything counts and is saved at once."""
import shlex
import time

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                             QMessageBox, QProgressBar, QPushButton, QScrollArea, QSlider, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

import fine
import sprites
import system
from brain import PROWL
from customize import Customize
from focus import LIMITS
from habits import WASH, ZOOM
from mischief import AMOUNTS, PAUSE
from hide import HIDE
from play import INVITE
from version import VERSION

NEW = {"hide": (2, 2)}      # setting -> the version that is marked as bringing it; later ones do not mark it any more

NAMES = ("Very rarely", "Rarely", "Normal", "Often", "Very often")
SPEEDS = ("Very slow", "Slow", "Normal", "Fast", "Very fast")
# (setting, title, what it means, seconds between two at the normal level | () for "how much" alone | None: only on or off)
DAILY = [
    ("roam", "Roam freely", "Walks anywhere on the screen, not only along the edges of windows.", ()),
    ("sleep", "Cat naps", "Dozes off now and then while you work. Without this it sleeps only when you are away.", ()),
    ("elements", "Climb on buttons", "Walks and sits on the buttons and fields of the window you use.", None),
    ("groom", "Wash", "Licks its paws, chest, sides, belly and tail, and one leg high in the air.", WASH),
    ("knead", "Knead the bed", "Treads softly with its paws before it lies down.", ()),
    ("zoom", "Sudden dashes", "Races up and down for no reason, then acts as if nothing had happened.", ZOOM),
    ("bunt", "Rub against the pointer", "When it walks up to a pointer that rests.", None),
    ("clumsy", "Miss a jump", "Misjudges the distance now and then, falls, and pretends that it meant to.", ()),
    ("cap", "Nightcap", "Wears a sleeping cap between 11 at night and 6 in the morning.", None),
]
PLAY = [
    ("hunt", "Hunt the pointer", "Creeps up, pounces and hangs on. Wave the pointer near the cat to tease it; a click or a good shake makes it let go.", PROWL),
    ("tricks", "Tricks", "Double-click for a somersault, circle around it to make it dizzy, too many clicks and it is offended.", None),
    ("invite", "Bring the ball", "Asks you for a game now and then.", INVITE),
    ("hide", "Hide and seek", "Slips behind a window and peeps out at its edges. When the pointer comes close it ducks; a quick click finds it.", HIDE),
    ("greet", "Welcome you back", "Comes running when you return after a few minutes.", None),
]
TYPING = [
    ("typist", "Watch you type", "Sits down beside the text and types along on a little keyboard, one tap for every key.", PAUSE["typist"]),
    ("typing", "Stand in the way", "Plants itself right in front of the text.", (90, 240)),
    ("eat", "Eat a word", "Deletes the last word you typed. Undo brings it back, and so does the cat's menu.", (180, 420)),
]
PRANKS = [
    ("push", "Push windows", "Leans against the side of a window.", ()),
    ("tug", "Drag windows", "Pulls them about with its teeth.", PAUSE["tug"]),
    ("shrink", "Shrink maximised windows", "Hangs on the title bar until the window comes down.", PAUSE["shrink"]),
    ("beg", "Get under the wheel", "Comes under the pointer while you scroll, to be petted instead. A click sends it away.", PAUSE["beg"]),
    ("clutter", "Make a mess while you are away", "Carries toys in until the screen is full.", ()),
]
WORLD = [
    ("magic", "Portals", "Travels through portals that bend the picture around them.", (90, 240)),
    ("web", "Live in web pages", "Walks on pictures and headings and watches videos with you. Needs the extension for Firefox or Chrome.", None),
    ("music", "Nod to music", "Puts on headphones and nods to the beat of whatever plays. In its sleep a sound makes it look up, and music wakes it.", None),
]
SOUNDS = [
    ("purr", "Purr", "While you pet it, also in its sleep.", None),
    ("meow", "Meow", "Mews, trills, yawns and all its other sounds.", None),
]
NEWS = [
    ("updates", "Look for new versions", "Asks GitHub once a day which version is the newest, and tells you once. It downloads nothing by itself.", None),
]
TITLES = {row[0]: row[1] for rows in (DAILY, PLAY, TYPING, PRANKS, WORLD) for row in rows}
STYLE = """
QListWidget { border: none; background: transparent; outline: 0; }
QListWidget::item { padding: 8px 12px; border-radius: 6px; margin: 1px 6px; }
QListWidget::item:selected { background: palette(highlight); color: palette(highlighted-text); }
QLabel#title { font-size: 17pt; font-weight: 600; }
QLabel#head { font-weight: 600; margin-top: 10px; }
QLabel#new { background: palette(highlight); color: palette(highlighted-text); border-radius: 7px; padding: 0 7px; font-size: 8pt; font-weight: 600; }
"""


def pace(span, amount):
    """(from, to) seconds between two, in words."""
    a, b = (s / amount for s in span)
    if b < 100:
        return f"every {round(a / 5) * 5 or 5}–{round(b / 5) * 5} s"
    a, b = max(1, round(a / 60)), max(1, round(b / 60))
    return f"every {a}–{b} min" if a != b else f"every {a} min"


def faint(text):
    label = QLabel(text)
    label.setWordWrap(True)
    look = label.palette()             # between the theme's text and its background
    a, b = look.color(look.ColorRole.WindowText), look.color(look.ColorRole.Window)
    mix = QColor(*(round(p * 0.68 + q * 0.32) for p, q in zip(a.getRgb()[:3], b.getRgb()[:3])))
    look.setColor(look.ColorRole.WindowText, mix)
    label.setPalette(look)
    return label


class Panel(QWidget):
    def __init__(self, pet):
        super().__init__()
        self.pet = pet
        self.setWindowTitle("PixelPet Settings")
        self.setStyleSheet(STYLE)
        self.boxes, self.sliders, self.labels, self.names, self.shows = {}, {}, {}, {}, {}
        self.showing = None        # which of them the cat is showing
        self.hint = QLabel()       # why it cannot
        self.hint.setWordWrap(True)
        self.hint.hide()
        self.nav, self.pages = QListWidget(), QStackedWidget()
        self.nav.setFixedWidth(180)
        self.nav.setIconSize(QSize(28, 28))
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)

        self.faces = []            # (nav item, arguments for sprites.cat)
        page = self.page("daily", "Daily life", "What the cat does all day by itself.", ("sit",))
        self.rows(page, DAILY)
        self.amount(page, "pace", "Walking speed", SPEEDS)
        page = self.page("play", "Hunt and play", "The ball and the fish are in the cat's menu: right-click the cat.", ("crouch", 0, "wide"))
        self.rows(page, PLAY)
        page = self.page("typing", "Typing", "Password fields and terminals are never looked at.", ("type", 1))
        self.rows(page, TYPING)
        page = self.page("pranks", "Mischief", "Never while something fills the screen.", ("hang", 0))
        self.rows(page, PRANKS)
        self.wish, allow = QLabel(), QPushButton("Allow…")
        self.wish.setWordWrap(True)
        allow.setVisible(system.CAN_ASK)
        allow.clicked.connect(system.ask_permission)
        self.wish_row = QWidget()
        row = QHBoxLayout(self.wish_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.wish, 1)
        row.addWidget(allow)
        self.focus_page()
        page = self.page("world", "Magic and music", "Music is only listened to for its beat, and nothing is stored.", ("air", 0, "happy"))
        self.rows(page, WORLD)
        self.sound_page()
        page = self.page("looks", "Looks", None, ("sit", 0, "happy"))
        self.looks = Customize(pet.settings["look"], lambda look: (pet.new_look(look), self.show_faces()))
        page.addWidget(self.looks)
        self.general_page()
        self.show_faces()

        for i in range(self.pages.count()):
            self.pages.widget(i).widget().layout().addStretch(1)
        side = QVBoxLayout()
        side.addWidget(self.nav, 1)
        body = QHBoxLayout()
        body.addLayout(side)
        line = QFrame(frameShape=QFrame.Shape.VLine)
        line.setEnabled(False)
        body.addWidget(line)
        body.addWidget(self.pages, 1)
        done = QPushButton("Close")
        done.clicked.connect(self.close)
        bottom = QHBoxLayout()
        words = QVBoxLayout()
        words.addWidget(self.hint)
        words.addWidget(self.wish_row)
        bottom.addLayout(words, 1)
        bottom.addWidget(done)
        box = QVBoxLayout(self)
        box.addLayout(body, 1)
        box.addLayout(bottom)
        self.nav.setCurrentRow(0)
        self.show_wish()
        QTimer(self, interval=1000, timeout=self.every_second).start()
        self.every_second()
        inside = self.pages.widget(self.names["looks"]).widget()      # the widest page; there is no scrolling sideways
        self.resize(max(880, inside.minimumSizeHint().width() + 260), 700)

    # --- building blocks -----------------------------------------------------------
    def page(self, key, name, note, face):
        """A new page; returns the layout for its rows."""
        inside = QWidget()
        box = QVBoxLayout(inside)
        box.setContentsMargins(18, 6, 18, 12)
        box.setSpacing(4)
        box.addWidget(QLabel(name, objectName="title"))
        if note:
            box.addWidget(faint(note))
        box.addSpacing(8)
        area = QScrollArea(widgetResizable=True, frameShape=QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(inside)
        self.names[key] = self.pages.addWidget(area)
        item = QListWidgetItem(name)
        self.nav.addItem(item)
        self.faces.append((item, face))
        return box

    def open_page(self, key):
        self.nav.setCurrentRow(self.names[key])

    def on_page(self, key):
        return self.pages.currentIndex() == self.names[key]

    def rows(self, page, rows):
        for key, title, about, span in rows:
            grid = QGridLayout()
            grid.setColumnStretch(0, 1)
            grid.setHorizontalSpacing(16)
            grid.setVerticalSpacing(0)
            box = self.boxes[key] = QCheckBox(title)
            box.setChecked(self.pet.settings[key])
            grid.addWidget(self.with_mark(box, key), 0, 0)
            text = faint(system.NOTES.get(key) or about)
            text.setIndent(26)
            grid.addWidget(text, 1, 0)
            if span is not None:
                bar, label = self.slider(key, title, NAMES, span)
                grid.addWidget(bar, 0, 1, Qt.AlignmentFlag.AlignVCenter)
                grid.addWidget(label, 1, 1, Qt.AlignmentFlag.AlignTop)
                for w in (bar, label):
                    w.setEnabled(box.isChecked())
                    box.toggled.connect(w.setEnabled)
            box.toggled.connect(lambda on, k=key: self.pet.change(k, on))
            if rows is not NEWS:
                grid.addWidget(self.show_button(key, title), 0, 2, 2, 1, Qt.AlignmentFlag.AlignVCenter)
            if key in system.MISSING:
                for w in (box, self.shows.get(key), self.sliders.get(key), self.labels.get(key)):
                    if w:
                        w.setEnabled(False)
            page.addLayout(grid)
            page.addSpacing(8)

    def with_mark(self, box, key):
        """The switch, and behind it "New" if this version brought it."""
        if tuple(int(n) for n in VERSION.split(".")[:2]) > NEW.get(key, (0, 0)):
            return box
        both = QWidget()
        row = QHBoxLayout(both)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(box)
        row.addWidget(QLabel("New", objectName="new"))
        row.addStretch(1)
        return both

    def show_button(self, key, title):
        button = self.shows[key] = QPushButton("Show")
        button.setFixedWidth(64)
        button.setToolTip("The cat does it right now, also when it is switched off")
        button.setAccessibleName(f"Show: {title}")
        button.clicked.connect(lambda: self.pet.show_me(key))
        return button

    def now_showing(self, key, excuse):
        """Told by the pet: the button of a show that goes on stops it."""
        for k, text in ((self.showing, "Show"), (key, "Stop")):
            if k in self.shows:
                self.shows[k].setText(text)
        self.showing = key
        if excuse or key:
            self.hint.setText(excuse or "")
            self.hint.setVisible(bool(excuse))

    def boxes_now(self):
        """Where the buttons and switches of the open page are, for a cat that climbs on them: (x, y, width, height) inside the window."""
        page = self.pages.currentWidget()
        out = []
        for w in (*page.findChildren(QPushButton), *page.findChildren(QSlider), *page.findChildren(QCheckBox)):
            if w.isVisible() and not w.visibleRegion().isEmpty():
                at = w.mapTo(self, w.rect().topLeft())
                out.append([at.x(), at.y(), w.width(), w.height()])
        return out

    def slider(self, key, title, names, span=()):
        bar = self.sliders[key] = QSlider(Qt.Orientation.Horizontal, minimum=1, maximum=5, pageStep=1)
        bar.setTickPosition(QSlider.TickPosition.TicksBelow)
        bar.setFixedWidth(210)
        bar.setAccessibleName(f"{title}: how much")
        bar.setValue(self.pet.settings["levels"].get(key, 3))
        label = self.labels[key] = QLabel()
        label.setFixedWidth(210)

        def describe():
            level = bar.value()
            text = names[level - 1]
            if key == "clutter":
                text += f" · up to {self.pet.brain.capacity()} toys"
            elif span:
                text += f" · {pace(span, AMOUNTS[level - 1])}"
            label.setText(text)
        describe()
        bar.valueChanged.connect(lambda v: (self.pet.set_level(key, v), describe()))
        return bar, label

    def amount(self, page, key, title, names):
        """A slider without a switch."""
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setHorizontalSpacing(16)
        bar, label = self.slider(key, title, names)
        grid.addWidget(QLabel(title), 0, 0)
        grid.addWidget(bar, 0, 1)
        grid.addWidget(label, 1, 1)
        grid.addWidget(self.show_button(key, title), 0, 2, 2, 1, Qt.AlignmentFlag.AlignVCenter)
        page.addLayout(grid)

    # --- pages of their own ------------------------------------------------------------
    def focus_page(self):
        page = self.page("focus", "Focus", "The cat leaves you in peace while you work, and comes to fetch you when it is time for a break. "
                         "Put it back into its house, and the next round begins.", ("sleep",))
        how, tell = self.pet.focus.set, self.pet.set_focus
        self.focus = {}
        row = QHBoxLayout()
        self.focus_now, self.focus_go = QLabel(), QPushButton()
        self.focus_go.clicked.connect(lambda: (self.pet.focus.stop() if self.pet.focus.phase == "focus" else self.pet.focus.start(), self.every_second()))
        row.addWidget(self.focus_now, 1)
        row.addWidget(self.focus_go)
        page.addLayout(row)

        def check(key, text, about=None):
            box = self.focus[key] = QCheckBox(text)
            box.setChecked(how[key])
            box.toggled.connect(lambda on: tell(key, on))
            if key in ("call", "home", "notify"):
                row = QHBoxLayout()
                row.addWidget(box, 1)
                row.addWidget(self.show_button(key, text))
                page.addLayout(row)
            else:
                page.addWidget(box)
            if about:
                note = faint(about)
                note.setIndent(26)
                page.addWidget(note)
            return box

        def number(key, text, unit):
            spin = self.focus[key] = QSpinBox(minimum=LIMITS[key][0], maximum=LIMITS[key][1], suffix=unit)
            spin.setValue(how[key])
            spin.setAccessibleName(text)
            spin.setFixedWidth(110)
            spin.valueChanged.connect(lambda v: tell(key, v))
            return QLabel(text), spin

        page.addWidget(QLabel("Timer", objectName="head"))
        timed = check("timed", "Work in rounds with breaks", "Without this, focus lasts until you stop it.")
        clock = QWidget()
        grid = QGridLayout(clock)
        grid.setContentsMargins(26, 4, 0, 4)
        grid.setColumnStretch(4, 1)
        for i, args in enumerate((("work", "Focus", " min"), ("rest", "Break", " min"), ("long", "Long break", " min"), ("rounds", "Long break after", " rounds"))):
            label, spin = number(*args)
            grid.addWidget(label, i // 2, i % 2 * 2)
            grid.addWidget(spin, i // 2, i % 2 * 2 + 1)
        clock.setEnabled(how["timed"])
        timed.toggled.connect(clock.setEnabled)
        page.addWidget(clock)
        check("house_starts", "Putting the cat into its house also starts the first round")

        page.addWidget(QLabel("When time is up", objectName="head"))
        call = check("call", "The cat comes to you and meows", "Click it, pet it or leave the desk, and the break begins.")
        label, spin = number("every", "One meow every", " s")
        row = QHBoxLayout()
        row.setContentsMargins(26, 0, 0, 0)
        row.addWidget(label)
        row.addWidget(spin)
        row.addStretch(1)
        page.addLayout(row)
        for w in (label, spin):
            w.setEnabled(how["call"])
            call.toggled.connect(w.setEnabled)
        check("notify", "Show a notification as well")

        page.addWidget(QLabel("The cat meanwhile", objectName="head"))
        mood = self.focus["mood"] = QComboBox()
        for key, text in (("sleep", "Sleeps most of the time"), ("quiet", "Sits about quietly, naps a little"), ("usual", "Lives as usual, without what is off below")):
            mood.addItem(text, key)
        mood.setCurrentIndex(mood.findData(how["mood"]))
        mood.currentIndexChanged.connect(lambda _: tell("mood", mood.currentData()))
        page.addWidget(mood, 0, Qt.AlignmentFlag.AlignLeft)
        home = check("home", "Goes into its house", "Place one from the cat's menu first.")
        home.setEnabled(how["mood"] != "usual")
        mood.currentIndexChanged.connect(lambda _: home.setEnabled(mood.currentData() != "usual"))
        check("quiet", "No sounds")
        page.addWidget(QLabel("Still allowed while you focus", objectName="head"))
        page.addWidget(faint("Only what is also switched on in its own page."))
        grid = QGridLayout()
        self.keep = {}
        for i, key in enumerate(k for k in TITLES if k not in ("cap", "magic", "clumsy")):
            box = self.keep[key] = QCheckBox(TITLES[key])
            box.setChecked(key in how["keep"])
            box.toggled.connect(lambda _: tell("keep", [k for k, b in self.keep.items() if b.isChecked()]))
            grid.addWidget(box, i // 2, i % 2)
        page.addLayout(grid)

    def sound_page(self):
        page = self.page("sound", "Sound", "Soft, only in answer to you, and silent while something fills the screen.", ("sit", 0, "meow"))
        self.rows(page, SOUNDS)
        row = QHBoxLayout()
        self.volume, self.percent = QSlider(Qt.Orientation.Horizontal, minimum=0, maximum=100, pageStep=10), QLabel()
        self.volume.setAccessibleName("Volume")
        self.volume.setValue(self.pet.settings["volume"])
        self.volume.setEnabled("meow" not in system.MISSING)
        self.percent.setMinimumWidth(50)
        self.settled = QTimer(self, singleShot=True, interval=250, timeout=self.try_volume)
        self.volume.valueChanged.connect(lambda _: (self.show_volume(), self.settled.start()))
        self.show_volume()
        for w, stretch in ((QLabel("Volume"), 0), (self.volume, 1), (self.percent, 0)):
            row.addWidget(w, stretch)
        page.addLayout(row)

    def general_page(self):
        page = self.page("general", "General", None, ("walk",))
        auto = QCheckBox("Start after login")
        auto.setChecked(system.autostart_on())
        auto.toggled.connect(system.set_autostart)
        page.addWidget(auto)
        self.update_rows(page)
        page.addWidget(QLabel("House", objectName="head"))
        page.addWidget(faint("The cat naps there. After “Move”, it hangs on the pointer until you click. Later, drag it by its roof."))
        row = QHBoxLayout()
        self.move_house, self.remove = QPushButton(), QPushButton("Put it away")
        self.move_house.clicked.connect(self.pet.house.pick_up)
        self.remove.clicked.connect(self.pet.house.put_away)
        row.addWidget(self.move_house)
        row.addWidget(self.remove)
        row.addStretch(1)
        page.addLayout(row)
        page.addWidget(QLabel("Start over", objectName="head"))
        reset = QPushButton("Reset all settings…")
        reset.clicked.connect(self.reset)
        page.addWidget(faint("Looks and house stay as they are."))
        page.addWidget(reset, 0, Qt.AlignmentFlag.AlignLeft)

    def update_rows(self, page):
        page.addWidget(QLabel("Updates", objectName="head"))
        self.rows(page, NEWS)
        news = self.pet.updates
        self.news, self.advice, self.bar = QLabel(), faint(""), QProgressBar(textVisible=False)
        self.advice.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.bar.setFixedHeight(8)
        self.act, self.where, self.whats = QPushButton(), QPushButton("Show in folder"), QPushButton("What is new")
        self.act.clicked.connect(self.next_step)
        self.where.clicked.connect(lambda: system.reveal(news.file))
        self.whats.clicked.connect(lambda: system.launch(news.page))
        row = QHBoxLayout()
        for button in (self.act, self.where, self.whats):
            row.addWidget(button)
        row.addStretch(1)
        for w in (self.news, self.bar, self.advice):
            page.addWidget(w)
        page.addLayout(row)
        news.changed.connect(self.show_news)
        self.show_news()

    def next_step(self):
        """The one button that leads from asking to installing."""
        news = self.pet.updates
        if news.file and not news.file.exists():    # moved or deleted meanwhile
            news.file = None
        if news.loading:
            news.cancel()
        elif news.file and system.package()[2]:
            system.launch(news.file)
        elif news.ready and not news.file:
            news.download()
        else:
            news.look()

    def show_news(self):
        news, (_, advice, opens) = self.pet.updates, system.package()
        size = f"{max(news.release.size / 1e6, 0.1):.1f} MB" if news.ready else ""
        step, busy = "Check now", False
        if news.asking:
            text, busy = "Asking GitHub…", True
        elif news.loading:
            text, step = f"Downloading PixelPet {news.newer}: {news.got / 1e6:.1f} of {size}", "Stop"
        elif news.file:
            text, step = f"PixelPet {news.newer} is in your downloads: {news.file.name}", "Install…" if opens else "Check again"
        elif news.ready:
            text, step = f"PixelPet {news.newer} is out. You have {VERSION}.", f"Download ({size})"
        elif news.newer:
            text = f"PixelPet {news.newer} is out, but the file for your system is not there yet."
        elif news.looked:
            text = f"PixelPet {VERSION} is the newest version. Looked at {time.strftime('%H:%M', time.localtime(news.looked))}."
        else:
            text = f"PixelPet {VERSION}"
        if not news.possible():                    # Qt came without what https needs
            busy, news_trouble = True, "Qt cannot speak https here. New versions are on the web page."
        else:
            news_trouble = news.trouble
        self.news.setText(text)
        self.act.setText(step)
        self.act.setEnabled(not busy)
        self.bar.setVisible(bool(news.loading))
        self.bar.setRange(0, 1000)
        self.bar.setValue(round(1000 * news.got / news.release.size) if news.ready else 0)
        self.where.setVisible(bool(news.file) and not news.loading)
        self.whats.setText("What is new" if news.newer else "All versions")
        self.advice.setText(news_trouble or (advice.format(file=shlex.quote(str(news.file))) if news.file else ""))
        self.advice.setVisible(bool(self.advice.text()))

    def reset(self):
        ask = QMessageBox.question(self, "PixelPet", "Reset all settings except looks and house?")
        if ask == QMessageBox.StandardButton.Yes:
            self.pet.reset()
            self.pet.panel = None
            self.close()
            self.pet.open_panel()

    # --- keeping up ------------------------------------------------------------------------
    def show_volume(self):
        self.percent.setText(f"{self.volume.value()}%")

    def try_volume(self):
        """Saved once the slider rests, with a mew to hear how loud it is now."""
        self.pet.save("volume", self.volume.value())
        self.pet.cry("mew")

    def every_second(self):
        self.show_wish()
        text = self.pet.focus_text()
        self.focus_now.setText(text or "Not focusing")
        phase = self.pet.focus.phase
        self.focus_go.setText("Stop" if phase == "focus" else "Next round" if phase else "Start focusing")
        housed = self.pet.brain.house is not None
        self.move_house.setText("Move the house" if housed else "Place a house")
        self.remove.setEnabled(housed)

    def show_wish(self):
        """What the system still has to allow, if anything that is switched on needs it."""
        wish = system.permission()
        self.wish.setText(wish or "")
        self.wish_row.setVisible(bool(wish))

    def show_faces(self):
        for item, args in self.faces:
            face = QPixmap.fromImage(fine.plain(sprites.cat(*args)))
            icon = QIcon(face)
            icon.addPixmap(face, QIcon.Mode.Selected)       # not tinted
            item.setIcon(icon)
