"""AZAR ELEC Wi-Fi mouse/typing client prototype.

Uses only the HTTP /cmd interface found in the supplied ESP32 firmware;
phone must already be connected to the device's Wi-Fi access point.
Not BLE. Requires Kivy and the companion desktop UDP receiver for actual
computer mouse/keyboard effects. This file is a source prototype, not an APK.
"""
import time
import urllib.request
import uuid

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget


class Pad(Widget):
    """Touch surface emitting MOVE deltas using the firmware's HTTP endpoint."""
    def __init__(self, send, **kwargs):
        super().__init__(**kwargs)
        self.send = send
        self.previous = None
        with self.canvas.before:
            Color(0.06, 0.12, 0.20, 1)
            self.bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._paint, size=self._paint)

    def _paint(self, *_):
        self.bg.pos, self.bg.size = self.pos, self.size

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self.previous = touch.pos
            touch.grab(self)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is self and self.previous:
            x, y = touch.pos
            px, py = self.previous
            dx, dy = round((x-px)*1.8), round((py-y)*1.8)
            self.previous = (x, y)
            if dx or dy:
                self.send(f"MOVE,{dx},{dy}")
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            self.previous = None
            return True
        return super().on_touch_up(touch)


class MouseApp(App):
    def build(self):
        self.title = "AZAR ELEC Wi-Fi Mouse"
        self.session = uuid.uuid4().hex
        self.seq = 0
        Window.clearcolor = (0.03, 0.06, 0.10, 1)
        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        root.add_widget(Label(text="AZAR ELEC | ماوس Wi-Fi", size_hint_y=None,
                              height=dp(42), color=(0.3, 0.78, 1, 1)))
        self.address = TextInput(text="http://192.168.4.1", multiline=False,
                                 size_hint_y=None, height=dp(44),
                                 hint_text="نشانی دستگاه (ESP32)")
        root.add_widget(self.address)
        self.status = Label(text="ابتدا به Wi-Fi دستگاه وصل شوید؛ سپس اتصال رایانه را برقرار کنید.",
                            size_hint_y=None, height=dp(45), font_size=dp(13))
        root.add_widget(self.status)
        pad = Pad(self.send_command)
        root.add_widget(pad)
        buttons = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        for title, cmd in (("کلیک چپ", "CLICK,L"), ("کلیک راست", "CLICK,R"),
                           ("اسکرول بالا", "SCROLL,2"), ("اسکرول پایین", "SCROLL,-2")):
            b = Button(text=title)
            b.bind(on_release=lambda _btn, c=cmd: self.send_command(c))
            buttons.add_widget(b)
        root.add_widget(buttons)
        root.add_widget(Label(text="تایپ زنده در رایانه", size_hint_y=None, height=dp(30)))
        self.editor = TextInput(hint_text="متن فارسی یا انگلیسی...", multiline=True,
                                size_hint_y=0.35)
        self.editor.bind(text=self.on_text)
        root.add_widget(self.editor)
        clear = Button(text="پاک کردن متن", size_hint_y=None, height=dp(46))
        clear.bind(on_release=lambda *_: setattr(self.editor, "text", ""))
        root.add_widget(clear)
        return root

    def send_command(self, command):
        base = self.address.text.strip().rstrip("/")
        if not base.startswith(("http://", "https://")):
            self.status.text = "نشانی باید با http:// یا https:// شروع شود."
            return
        url = base + "/cmd"
        def work():
            try:
                req = urllib.request.Request(url, data=command.encode("utf-8"),
                    headers={"Content-Type": "text/plain"}, method="POST")
                with urllib.request.urlopen(req, timeout=2) as response:
                    result = f"پاسخ دستگاه: HTTP {response.status}"
            except Exception as exc:
                result = f"اتصال ناموفق: {exc}"
            Clock.schedule_once(lambda _dt: setattr(self.status, "text", result))
        # Keep network I/O off the UI thread.
        import threading
        threading.Thread(target=work, daemon=True).start()

    def on_text(self, _widget, value):
        # Firmware/client contract confirmed in the supplied source: SYNC|id|seq|text.
        # Cap by UTF-8 bytes to remain within the firmware command limit.
        while len(value.encode("utf-8")) > 4000:
            value = value[:-1]
        self.seq += 1
        self.send_command(f"SYNC|{self.session}|{self.seq}|{value}")


if __name__ == "__main__":
    MouseApp().run()
