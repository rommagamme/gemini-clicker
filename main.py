import json
import os
import time
from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

# Тёмная тема (космический стиль)
BG_COLOR = (0.07, 0.08, 0.14, 1)
CARD_COLOR = (0.12, 0.14, 0.23, 1)
ACCENT_COLOR = (0.29, 0.56, 0.96, 1)
ACCENT_PRESSED = (0.20, 0.42, 0.80, 1)
GOLD_COLOR = (1.0, 0.82, 0.28, 1)
GREEN_COLOR = (0.24, 0.78, 0.48, 1)
DISABLED_COLOR = (0.22, 0.24, 0.32, 1)
MUTED_TEXT = (0.68, 0.72, 0.84, 1)
DANGER_COLOR = (0.85, 0.28, 0.32, 1)

Window.clearcolor = BG_COLOR


def format_num(value):
    """Форматирует большие числа в компактный вид (1.2K, 3.4M и т.д.)."""
    value = float(value)
    if value < 1000:
        return str(int(value))
    for suffix, threshold in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if value >= threshold:
            return f"{value / threshold:.2f}{suffix}"
    return str(int(value))


class RoundedCard(BoxLayout):
    """Контейнер со скруглёнными углами."""

    def __init__(self, bg_color=CARD_COLOR, radius=dp(16), **kwargs):
        super().__init__(**kwargs)
        self._bg_color = bg_color
        self._radius = radius
        with self.canvas.before:
            self._color_instr = Color(*self._bg_color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
        self.bind(pos=self._update_rect, size=self._update_rect)

    def _update_rect(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size


class ClickCircleButton(Button):
    """Большая круглая кнопка кликера с анимацией нажатия."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_color = (0, 0, 0, 0)
        self.background_normal = ""
        self.background_down = ""
        self._scale = 1.0

        with self.canvas.before:
            self._glow_color = Color(0.29, 0.56, 0.96, 0.25)
            self._glow = Ellipse()
            self._ring_color = Color(0.45, 0.72, 1.0, 0.9)
            self._ring = Ellipse()
            self._core_color = Color(*ACCENT_COLOR)
            self._core = Ellipse()

        self.bind(pos=self._redraw, size=self._redraw, state=self._on_state)

    def _redraw(self, *_args):
        cx, cy = self.center_x, self.center_y
        diameter = min(self.width, self.height) * self._scale

        glow_d = diameter * 1.12
        self._glow.size = (glow_d, glow_d)
        self._glow.pos = (cx - glow_d / 2, cy - glow_d / 2)

        ring_d = diameter
        self._ring.size = (ring_d, ring_d)
        self._ring.pos = (cx - ring_d / 2, cy - ring_d / 2)

        core_d = diameter * 0.90
        self._core.size = (core_d, core_d)
        self._core.pos = (cx - core_d / 2, cy - core_d / 2)

    def _on_state(self, _inst, value):
        if value == "down":
            self._core_color.rgba = ACCENT_PRESSED
            self._scale = 0.91
        else:
            self._core_color.rgba = ACCENT_COLOR
            self._scale = 1.0
        self._redraw()


class FloatingText(Label):
    """Всплывающий текст '+N' при каждом клике."""

    def __init__(self, text_value, pos, color=GOLD_COLOR, **kwargs):
        super().__init__(
            text=text_value,
            font_size=dp(22),
            bold=True,
            color=color,
            size_hint=(None, None),
            size=(dp(120), dp(36)),
            **kwargs,
        )
        self.center = pos

    def play(self):
        anim = Animation(
            y=self.y + dp(75),
            opacity=0,
            duration=0.65,
            transition="out_cubic",
        )
        anim.bind(on_complete=self._remove)
        anim.start(self)

    def _remove(self, *_args):
        if self.parent:
            self.parent.remove_widget(self)


class UpgradeRow(RoundedCard):
    """Карточка одного улучшения в магазине."""

    def __init__(self, upgrade_id, info, buy_callback, **kwargs):
        super().__init__(
            orientation="horizontal",
            padding=(dp(14), dp(10)),
            spacing=dp(10),
            size_hint_y=None,
            height=dp(74),
            **kwargs,
        )
        self.upgrade_id = upgrade_id
        self.buy_callback = buy_callback

        text_box = BoxLayout(orientation="vertical", spacing=dp(2))
        self.title_label = Label(
            text=f"{info['name']}  (ур. 0)",
            font_size=dp(15),
            bold=True,
            halign="left",
            valign="bottom",
            color=(1, 1, 1, 1),
        )
        self.title_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        self.desc_label = Label(
            text=info["desc"],
            font_size=dp(12),
            halign="left",
            valign="top",
            color=MUTED_TEXT,
        )
        self.desc_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        text_box.add_widget(self.title_label)
        text_box.add_widget(self.desc_label)

        self.buy_btn = Button(
            text="Купить",
            size_hint=(None, 1),
            width=dp(108),
            background_normal="",
            background_color=GREEN_COLOR,
            font_size=dp(13),
            bold=True,
            color=(1, 1, 1, 1),
        )
        self.buy_btn.bind(on_release=lambda *_: self.buy_callback(self.upgrade_id))

        self.add_widget(text_box)
        self.add_widget(self.buy_btn)

    def refresh(self, name, level, cost, affordable):
        self.title_label.text = f"{name}  (ур. {level})"
        self.buy_btn.text = f"{format_num(cost)}"
        self.buy_btn.background_color = GREEN_COLOR if affordable else DISABLED_COLOR
        self.buy_btn.color = (1, 1, 1, 1) if affordable else MUTED_TEXT


class ClickerRoot(BoxLayout):
    score = NumericProperty(0)
    per_click = NumericProperty(1)
    per_second = NumericProperty(0)
    combo_text = StringProperty("Комбо: x1")

    UPGRADES = [
        {
            "id": "finger",
            "name": "Сильный палец",
            "desc": "+1 за клик",
            "base_cost": 15,
            "scale": 1.45,
            "click_bonus": 1,
            "cps_bonus": 0,
        },
        {
            "id": "auto",
            "name": "Автокликер",
            "desc": "+1 в секунду",
            "base_cost": 40,
            "scale": 1.50,
            "click_bonus": 0,
            "cps_bonus": 1,
        },
        {
            "id": "quantum",
            "name": "Квантовый тап",
            "desc": "+5 за клик",
            "base_cost": 180,
            "scale": 1.55,
            "click_bonus": 5,
            "cps_bonus": 0,
        },
        {
            "id": "farm",
            "name": "Мини-ферма",
            "desc": "+10 в секунду",
            "base_cost": 450,
            "scale": 1.60,
            "click_bonus": 0,
            "cps_bonus": 10,
        },
        {
            "id": "reactor",
            "name": "Турбо-реактор",
            "desc": "+50 в секунду",
            "base_cost": 2200,
            "scale": 1.65,
            "click_bonus": 0,
            "cps_bonus": 50,
        },
    ]

    def __init__(self, save_path, **kwargs):
        super().__init__(
            orientation="vertical",
            padding=dp(16),
            spacing=dp(12),
            **kwargs,
        )
        self.save_path = save_path
        self.levels = {u["id"]: 0 for u in self.UPGRADES}
        self.total_clicks = 0
        self._click_times = []
        self.combo_mult = 1
        self.upgrade_rows = {}

        self._build_ui()
        self._load_game()
        self._recalc_stats()
        self._refresh_ui()

        # Пассивный доход 10 раз в секунду для плавности
        Clock.schedule_interval(self._tick, 0.1)
        # Автосохранение каждые 5 секунд
        Clock.schedule_interval(lambda *_: self._save_game(), 5.0)

    def _build_ui(self):
        # Верхняя панель со счётом
        header = RoundedCard(
            orientation="vertical",
            padding=(dp(14), dp(12)),
            spacing=dp(4),
            size_hint_y=None,
            height=dp(124),
        )
        self.score_label = Label(
            text="0",
            font_size=dp(40),
            bold=True,
            color=GOLD_COLOR,
        )
        self.stats_label = Label(
            text="+1 за клик   |   0 / сек",
            font_size=dp(14),
            color=MUTED_TEXT,
        )
        self.combo_label = Label(
            text="Комбо: x1",
            font_size=dp(13),
            bold=True,
            color=(0.45, 0.85, 1.0, 1),
        )
        header.add_widget(self.score_label)
        header.add_widget(self.stats_label)
        header.add_widget(self.combo_label)
        self.add_widget(header)

        # Область с кнопкой кликера (слой для всплывающих чисел поверх)
        self.click_area = Widget(size_hint_y=0.42)
        self.click_btn = ClickCircleButton(
            text="ТАП!",
            font_size=dp(28),
            bold=True,
            color=(1, 1, 1, 1),
            size_hint=(None, None),
            size=(dp(190), dp(190)),
        )
        self.click_btn.bind(on_press=self._on_tap)
        self.click_area.add_widget(self.click_btn)
        self.click_area.bind(size=self._center_button, pos=self._center_button)
        self.add_widget(self.click_area)

        # Заголовок магазина
        shop_header = BoxLayout(size_hint_y=None, height=dp(32))
        shop_title = Label(
            text="Улучшения",
            font_size=dp(17),
            bold=True,
            halign="left",
            color=(1, 1, 1, 1),
        )
        shop_title.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        reset_btn = Button(
            text="Сброс",
            size_hint=(None, 1),
            width=dp(76),
            background_normal="",
            background_color=DANGER_COLOR,
            font_size=dp(12),
            bold=True,
        )
        reset_btn.bind(on_release=self._confirm_reset)

        shop_header.add_widget(shop_title)
        shop_header.add_widget(reset_btn)
        self.add_widget(shop_header)

        # Прокручиваемый список улучшений
        scroll = ScrollView(size_hint_y=0.58)
        self.shop_list = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            size_hint_y=None,
            padding=(0, dp(2)),
        )
        self.shop_list.bind(minimum_height=self.shop_list.setter("height"))

        for info in self.UPGRADES:
            row = UpgradeRow(info["id"], info, self._buy_upgrade)
            self.upgrade_rows[info["id"]] = row
            self.shop_list.add_widget(row)

        scroll.add_widget(self.shop_list)
        self.add_widget(scroll)

    def _center_button(self, *_args):
        side = min(self.click_area.width, self.click_area.height) * 0.85
        side = max(dp(120), min(side, dp(230)))
        self.click_btn.size = (side, side)
        self.click_btn.center = self.click_area.center

    def _get_cost(self, info):
        level = self.levels[info["id"]]
        return int(info["base_cost"] * (info["scale"] ** level))

    def _recalc_stats(self):
        click_val = 1
        cps_val = 0
        for info in self.UPGRADES:
            lvl = self.levels[info["id"]]
            click_val += info["click_bonus"] * lvl
            cps_val += info["cps_bonus"] * lvl
        self.per_click = click_val
        self.per_second = cps_val

    def _update_combo(self, now):
        # Считаем клики за последние 1.8 секунды
        self._click_times = [t for t in self._click_times if now - t <= 1.8]
        cps = len(self._click_times) / 1.8
        if cps >= 7:
            self.combo_mult = 5
        elif cps >= 5:
            self.combo_mult = 3
        elif cps >= 3:
            self.combo_mult = 2
        else:
            self.combo_mult = 1

    def _on_tap(self, _btn):
        now = time.monotonic()
        self._click_times.append(now)
        self._update_combo(now)

        gain = self.per_click * self.combo_mult
        self.score += gain
        self.total_clicks += 1

        # Показываем всплывающее "+N" возле точки касания
        touch = getattr(_btn, "last_touch", None)
        if touch and self.click_area.collide_point(*touch.pos):
            spawn_pos = touch.pos
        else:
            spawn_pos = (self.click_btn.center_x, self.click_btn.top - dp(10))

        color = (1.0, 0.45, 0.25, 1) if self.combo_mult >= 3 else GOLD_COLOR
        floater = FloatingText(f"+{format_num(gain)}", spawn_pos, color=color)
        self.click_area.add_widget(floater)
        floater.play()

        self._refresh_ui()

    def _tick(self, dt):
        now = time.monotonic()
        old_mult = self.combo_mult
        self._update_combo(now)

        if self.per_second > 0:
            self.score += self.per_second * dt
            self._refresh_ui()
        elif old_mult != self.combo_mult:
            self._refresh_ui()

    def _buy_upgrade(self, upgrade_id):
        info = next(u for u in self.UPGRADES if u["id"] == upgrade_id)
        cost = self._get_cost(info)
        if self.score < cost:
            return
        self.score -= cost
        self.levels[upgrade_id] += 1
        self._recalc_stats()
        self._save_game()
        self._refresh_ui()

    def _refresh_ui(self):
        self.score_label.text = format_num(self.score)
        effective_click = self.per_click * self.combo_mult
        self.stats_label.text = (
            f"+{format_num(effective_click)} за клик   |   {format_num(self.per_second)} / сек"
        )
        self.combo_label.text = f"Комбо: x{self.combo_mult}"
        if self.combo_mult >= 5:
            self.combo_label.color = (1.0, 0.35, 0.35, 1)
        elif self.combo_mult >= 3:
            self.combo_label.color = GOLD_COLOR
        elif self.combo_mult >= 2:
            self.combo_label.color = GREEN_COLOR
        else:
            self.combo_label.color = (0.45, 0.85, 1.0, 1)

        for info in self.UPGRADES:
            uid = info["id"]
            cost = self._get_cost(info)
            self.upgrade_rows[uid].refresh(
                info["name"],
                self.levels[uid],
                cost,
                self.score >= cost,
            )

    def _confirm_reset(self, *_args):
        content = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(12))
        content.add_widget(
            Label(text="Сбросить весь прогресс?", font_size=dp(16), color=(1, 1, 1, 1))
        )
        btns = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(44))
        yes_btn = Button(text="Да, сбросить", background_normal="", background_color=DANGER_COLOR)
        no_btn = Button(text="Отмена", background_normal="", background_color=DISABLED_COLOR)
        btns.add_widget(no_btn)
        btns.add_widget(yes_btn)
        content.add_widget(btns)

        popup = Popup(
            title="Подтверждение",
            content=content,
            size_hint=(0.82, 0.30),
            auto_dismiss=True,
        )
        no_btn.bind(on_release=popup.dismiss)

        def do_reset(*_):
            self.score = 0
            self.total_clicks = 0
            self.levels = {u["id"]: 0 for u in self.UPGRADES}
            self._click_times.clear()
            self.combo_mult = 1
            self._recalc_stats()
            self._save_game()
            self._refresh_ui()
            popup.dismiss()

        yes_btn.bind(on_release=do_reset)
        popup.open()

    def _save_game(self):
        try:
            data = {
                "score": float(self.score),
                "total_clicks": int(self.total_clicks),
                "levels": self.levels,
            }
            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def _load_game(self):
        if not os.path.exists(self.save_path):
            return
        try:
            with open(self.save_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.score = float(data.get("score", 0))
            self.total_clicks = int(data.get("total_clicks", 0))
            saved_levels = data.get("levels", {})
            for uid in self.levels:
                self.levels[uid] = int(saved_levels.get(uid, 0))
        except (OSError, ValueError, TypeError):
            pass


class ClickerApp(App):
    def build(self):
        self.title = "Star Clicker"
        save_path = os.path.join(self.user_data_dir, "save_data.json")
        self.root_widget = ClickerRoot(save_path=save_path)
        return self.root_widget

    def on_pause(self):
        self.root_widget._save_game()
        return True

    def on_stop(self):
        self.root_widget._save_game()


if __name__ == "__main__":
    ClickerApp().run()
