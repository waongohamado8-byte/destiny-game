"""
Tir à l'arc pour Android (Python + Kivy)

Commandes (tactile) :
  - Posez le doigt n'importe où et tirez vers l'arrière (glissez).
    La flèche part dans la direction opposée à votre glissement ;
    plus vous tirez loin, plus elle va vite.
  - Relâchez pour tirer. Une trajectoire en pointillés vous aide à viser.
  - Visez les cibles : le centre rapporte 10 points, le cercle moyen 5, l'extérieur 2.
  - Vous avez 10 flèches. Touchez l'écran après la partie pour rejouer.
"""

import math

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, Triangle
from kivy.metrics import dp
from kivy.uix.label import Label
from kivy.uix.widget import Widget

GRAVITY = dp(900)             # accélération (pixels par seconde²)
MAX_PULL = dp(220)            # tirage maximal
MIN_PULL = dp(15)             # tirage minimal pour tirer
POWER = 6.0                   # vitesse = tirage × POWER
ARROWS_PER_GAME = 10
TRAJECTORY_STEPS = 25
TRAJECTORY_DT = 0.05


class ArcheryGame(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.hud = Label(font_size="18sp", size_hint=(None, None), halign="left")
        self.add_widget(self.hud)
        self.targets = []
        self.time = 0.0
        self.reset()
        Clock.schedule_interval(self.update, 1 / 60)

    def reset(self):
        self.score = 0
        self.arrows_left = ARROWS_PER_GAME
        self.flying = []   # flèches en vol
        self.stuck = []    # flèches plantées dans une cible
        self.game_over = False
        self.drag_start = None
        self.drag_now = None
        self.targets = []  # recréées dans update() quand la taille est connue

    # ---------- Géométrie ----------
    @property
    def ground_y(self):
        return self.height * 0.15

    @property
    def bow_pos(self):
        return (self.width * 0.12, self.ground_y + self.height * 0.18)

    def create_targets(self):
        # (hauteur, position horizontale, rayon, vitesse, amplitude) en fractions de l'écran
        specs = [
            (0.45, 0.55, 0.07, 0.8, 0.12),
            (0.66, 0.70, 0.055, 1.2, 0.10),
            (0.84, 0.60, 0.045, 1.6, 0.14),
        ]
        for y, base_x, r, speed, amp in specs:
            self.targets.append({
                "y": y, "base_x": base_x, "r": r,
                "speed": speed, "amp": amp,
                "phase": len(self.targets) * 1.7,
            })

    def target_pos(self, t):
        x = (t["base_x"] + t["amp"] * math.sin(self.time * t["speed"] + t["phase"])) * self.width
        y = self.ground_y + t["y"] * self.height
        return x, y

    def target_radius(self, t):
        return t["r"] * min(self.width, self.height)

    # ---------- Contrôles tactiles ----------
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if self.game_over:
            self.reset()
            return True
        if self.arrows_left > 0:
            self.drag_start = touch.pos
            self.drag_now = touch.pos
        return True

    def on_touch_move(self, touch):
        if self.drag_start:
            self.drag_now = touch.pos
        return True

    def on_touch_up(self, touch):
        if self.drag_start:
            px, py = self.pull_vector()
            if math.hypot(px, py) >= MIN_PULL:
                self.shoot(px, py)
            self.drag_start = None
            self.drag_now = None
        return True

    def pull_vector(self):
        """Vecteur de tirage (glissement inversé), limité à MAX_PULL."""
        if not (self.drag_start and self.drag_now):
            return 0.0, 0.0
        px = self.drag_start[0] - self.drag_now[0]
        py = self.drag_start[1] - self.drag_now[1]
        mag = math.hypot(px, py)
        if mag > MAX_PULL:
            px *= MAX_PULL / mag
            py *= MAX_PULL / mag
        return px, py

    def shoot(self, px, py):
        bx, by = self.bow_pos
        self.flying.append({"x": bx, "y": by, "vx": px * POWER, "vy": py * POWER})
        self.arrows_left -= 1

    # ---------- Logique ----------
    def check_target_hit(self, arrow):
        for t in self.targets:
            tx, ty = self.target_pos(t)
            radius = self.target_radius(t)
            d = math.hypot(arrow["x"] - tx, arrow["y"] - ty)
            if d <= radius:
                if d <= radius * 0.3:
                    points = 10
                elif d <= radius * 0.6:
                    points = 5
                else:
                    points = 2
                self.score += points
                self.stuck.append({
                    "target": t,
                    "dx": arrow["x"] - tx,
                    "dy": arrow["y"] - ty,
                    "angle": math.atan2(arrow["vy"], arrow["vx"]),
                })
                return True
        return False

    def update(self, dt):
        if self.width <= 0:
            return
        self.time += dt
        if not self.targets:
            self.create_targets()

        for arrow in self.flying[:]:
            arrow["vy"] -= GRAVITY * dt
            arrow["x"] += arrow["vx"] * dt
            arrow["y"] += arrow["vy"] * dt
            if self.check_target_hit(arrow):
                self.flying.remove(arrow)
            elif (arrow["y"] <= self.ground_y or arrow["x"] > self.width + dp(50)
                  or arrow["x"] < -dp(50) or arrow["y"] > self.height + dp(100)):
                self.flying.remove(arrow)

        if self.arrows_left == 0 and not self.flying and not self.game_over:
            self.game_over = True

        self.draw_scene()

    # ---------- Affichage ----------
    def draw_arrow(self, tip, angle):
        tx, ty = tip
        length = dp(45)
        dx, dy = math.cos(angle), math.sin(angle)
        px, py = -dy, dx
        tail = (tx - dx * length, ty - dy * length)
        base = (tx - dx * dp(12), ty - dy * dp(12))
        Color(0.45, 0.3, 0.1, 1)
        Line(points=[tail[0], tail[1], tx, ty], width=dp(2))
        Color(0.75, 0.75, 0.8, 1)
        Triangle(points=[tx, ty,
                         base[0] + px * dp(5), base[1] + py * dp(5),
                         base[0] - px * dp(5), base[1] - py * dp(5)])

    def draw_scene(self):
        self.canvas.clear()
        ground = self.ground_y
        with self.canvas:
            # Ciel et herbe
            Color(0.55, 0.8, 1, 1)
            Rectangle(pos=(0, 0), size=self.size)
            Color(0.35, 0.6, 0.25, 1)
            Rectangle(pos=(0, 0), size=(self.width, ground))

            # Cibles
            for t in self.targets:
                x, y = self.target_pos(t)
                r = self.target_radius(t)
                Color(0.9, 0.2, 0.2, 1)
                Ellipse(pos=(x - r, y - r), size=(2 * r, 2 * r))
                Color(1, 1, 1, 1)
                Ellipse(pos=(x - r * 0.6, y - r * 0.6), size=(r * 1.2, r * 1.2))
                Color(1, 0.85, 0.1, 1)
                Ellipse(pos=(x - r * 0.3, y - r * 0.3), size=(r * 0.6, r * 0.6))

            # Flèches plantées (suivent la cible)
            for s in self.stuck:
                tx, ty = self.target_pos(s["target"])
                self.draw_arrow((tx + s["dx"], ty + s["dy"]), s["angle"])

            # Flèches en vol
            for a in self.flying:
                self.draw_arrow((a["x"], a["y"]), math.atan2(a["vy"], a["vx"]))

            # Arc et visée
            bx, by = self.bow_pos
            px, py = self.pull_vector()
            pulling = math.hypot(px, py) >= MIN_PULL
            if pulling and self.arrows_left > 0:
                vx, vy = px * POWER, py * POWER
                aim = math.atan2(vy, vx)
                pull_mag = math.hypot(px, py)
            else:
                aim = 0.0
                pull_mag = 0.0

            R = dp(60)
            arc = []
            for i in range(-12, 13):
                a = aim + math.radians(i * 6)
                arc += [bx + R * math.cos(a), by + R * math.sin(a)]
            Color(0.4, 0.25, 0.1, 1)
            Line(points=arc, width=dp(3))

            p1 = (bx + R * math.cos(aim - math.radians(72)),
                  by + R * math.sin(aim - math.radians(72)))
            p2 = (bx + R * math.cos(aim + math.radians(72)),
                  by + R * math.sin(aim + math.radians(72)))
            mid = (bx - math.cos(aim) * pull_mag * 0.5, by - math.sin(aim) * pull_mag * 0.5)
            Color(1, 1, 1, 1)
            Line(points=[p1[0], p1[1], mid[0], mid[1], p2[0], p2[1]], width=dp(1.5))

            if pulling and self.arrows_left > 0:
                tip = (mid[0] + math.cos(aim) * dp(15), mid[1] + math.sin(aim) * dp(15))
                self.draw_arrow(tip, aim)

                # Trajectoire prévue
                Color(1, 1, 1, 0.8)
                for i in range(1, TRAJECTORY_STEPS + 1):
                    t = i * TRAJECTORY_DT
                    x = bx + vx * t
                    y = by + vy * t - 0.5 * GRAVITY * t * t
                    if y <= ground:
                        break
                    Ellipse(pos=(x - dp(2), y - dp(2)), size=(dp(4), dp(4)))

        # Texte
        if self.game_over:
            self.hud.text = (f"Partie terminée !\nScore : {self.score}\n"
                             "Touchez l'écran pour rejouer")
        else:
            self.hud.text = f"Score : {self.score}     Flèches : {self.arrows_left}"
        self.hud.texture_update()
        self.hud.size = self.hud.texture_size
        self.hud.pos = (dp(15), self.height - self.hud.height - dp(15))


class ArcheryApp(App):
    def build(self):
        Window.clearcolor = (0.55, 0.8, 1, 1)
        return ArcheryGame()


if __name__ == "__main__":
    ArcheryApp().run()
