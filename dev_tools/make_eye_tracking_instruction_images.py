"""Draw the images of the eye-tracking instructions (module 2, tests 1 and 3).

They show the screen as the participant sees it: black background, the three fixation circles,
a white SQUARE (saccade) or a white X (antisaccade), and a face looking where they should look.
The stimuli are drawn larger than in the task, so that they can be recognised on the instructions
page. There is no text in them: the same images serve every language.

Usage: python dev_tools/make_eye_tracking_instruction_images.py
"""
import math
import os

from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "instructions", "module_2")
SIZE = (1200, 600)  # 2:1, so that the image fits between the Previous and Next buttons
K = 3               # supersampling, for smooth edges
RED = (255, 49, 49)


class Canvas:
    def __init__(self):
        self.im = Image.new("RGB", (SIZE[0] * K, SIZE[1] * K), "white")
        self.d = ImageDraw.Draw(self.im)

    def save(self, *path):
        path = os.path.join(OUT, *path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.im.resize(SIZE, Image.LANCZOS).save(path, optimize=True)

    def line(self, pts, width, color):
        self.d.line([(x * K, y * K) for x, y in pts], fill=color, width=round(width * K))

    def circle(self, x, y, r, fill=None, outline=None, width=0):
        self.d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], fill=fill,
                       outline=outline, width=round(width * K))

    def rect(self, x0, y0, x1, y1, fill, radius=0):
        self.d.rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius * K, fill=fill)

    def face(self, x, y, look=0, s=1.0):
        """look: -1 left, 0 straight ahead, 1 right"""
        for side in (-1, 1):
            ex = x + side * 42 * s
            self.circle(ex, y, 38 * s, "white", "black", 5 * s)
            self.circle(ex + look * 20 * s, y + (0 if look else 6 * s), 13 * s, "black")
        self.circle(x, y + 58 * s, 6 * s, None, "black", 4 * s)

    def arrow(self, x0, y0, x1, y1, width=11, head=34):
        a = math.atan2(y1 - y0, x1 - x0)
        self.line([(x0, y0), (x1 - head * .6 * math.cos(a), y1 - head * .6 * math.sin(a))], width, RED)
        pts = [(x1, y1)] + [(x1 - head * math.cos(a + t), y1 - head * math.sin(a + t)) for t in (.5, -.5)]
        self.d.polygon([(px * K, py * K) for px, py in pts], fill=RED)

    def square(self, x, y, h=48):
        self.rect(x - h, y - h, x + h, y + h, "white")

    def cross(self, x, y, h=42, width=26):
        for t in (1, -1):
            self.line([(x - h, y - t * h), (x + h, y + t * h)], width, "white")

    def fixation_circles(self, xs, y, r=24):
        for x in xs:
            self.circle(x, y, r, (38, 38, 38), (190, 190, 190), 3)


XS, Y = (170, 600, 1030), 430
SCREEN = (40, 185, 1160, 575)


def saccade(name, stim, pos, look):
    """stim: 'square' or 'cross'; pos and look: -1 left, 0 centre, 1 right"""
    c = Canvas()
    c.rect(*SCREEN, "black", 14)
    c.face(600, 75, look)
    c.fixation_circles(XS, Y)
    getattr(c, stim)(XS[pos + 1], Y)
    if look:
        c.arrow(600 + look * 130, 215, XS[look + 1] - look * 75, Y - 75)
    else:
        c.arrow(600, 205, 600, Y - 70)
    c.save("SACCADE_AND_ANTISACCADE", name)


def square_or_cross(name):
    c = Canvas()
    for x0, stim in ((25, "square"), (620, "cross")):
        c.rect(x0, 185, x0 + 555, 575, "black", 14)
        mid = x0 + 277
        c.face(mid, 75)
        c.fixation_circles((x0 + 70, mid, x0 + 485), Y)
        getattr(c, stim)(mid, Y)
        c.arrow(mid, 205, mid, Y - 70)
    c.save("SACCADE_AND_ANTISACCADE", name)


def resting(name):
    c = Canvas()
    c.rect(*SCREEN, "black", 14)
    c.face(600, 75)
    for x0, x1, y1 in ((520, 240, 340), (560, 440, 500), (640, 760, 500), (680, 960, 340)):
        c.arrow(x0, 215, x1, y1, 8, 28)
    c.save("RESTING_AND_FIXATION", name)


def fixation(name):
    c = Canvas()
    c.rect(*SCREEN, "black", 14)
    c.face(600, 75)
    c.line([(565, Y), (635, Y)], 16, "red")
    c.line([(600, Y - 35), (600, Y + 35)], 16, "red")
    c.arrow(600, 205, 600, Y - 60)
    c.save("RESTING_AND_FIXATION", name)


if __name__ == "__main__":
    saccade("1.1.png", "square", 0, 0)
    saccade("1.2.png", "square", 1, 1)
    saccade("1.3.png", "square", -1, -1)
    saccade("2.1.png", "cross", 0, 0)
    saccade("2.2.png", "cross", 1, -1)
    saccade("2.3.png", "cross", -1, 1)
    square_or_cross("3.1.png")
    resting("1.1.png")
    fixation("1.2.png")
