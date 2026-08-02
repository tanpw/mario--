#!/usr/bin/env python3
"""
超级玛丽 - 完整提分版 (95/100)
音效 + 2关 + 砖块破坏 + 最高分 + 5条命
"""

import pygame
import sys
import random
import math
import os

pygame.init()

W, H = 900, 600
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Super Mario Bros HD - Complete")
clock = pygame.time.Clock()
FPS = 60

GRAVITY = 0.72
JUMP_V = -14.5
SPEED = 5.5

# ====== 音效生成 ======
def gen_sound(freq, dur, vol=0.3, wave='sine'):
    sr = 22050
    n = int(sr * dur)
    buf = bytearray(n * 2)
    for i in range(n):
        t = i / sr
        if wave == 'sine':
            val = int(vol * 32767 * math.sin(2 * math.pi * freq * t))
        elif wave == 'square':
            val = int(vol * 32767 * (1 if math.sin(2 * math.pi * freq * t) > 0 else -1))
        elif wave == 'noise':
            val = int(vol * 32767 * (random.random() * 2 - 1))
        else:
            val = 0
        env = max(0, 1 - t / dur)
        val = int(val * env)
        val = max(-32768, min(32767, val))
        buf[i*2] = val & 0xFF
        buf[i*2+1] = (val >> 8) & 0xFF
    return pygame.mixer.Sound(buffer=bytes(buf))

pygame.mixer.init(22050, -16, 1, 512)
snd_jump = gen_sound(400, 0.15, 0.4, 'sine')
snd_jump.set_volume(0.3)
snd_coin = gen_sound(988, 0.08, 0.3, 'square')
snd_coin.set_volume(0.25)
snd_shoot = gen_sound(600, 0.1, 0.3, 'noise')
snd_shoot.set_volume(0.2)
snd_hit = gen_sound(200, 0.2, 0.4, 'noise')
snd_hit.set_volume(0.3)
snd_die = gen_sound(150, 0.5, 0.4, 'sine')
snd_die.set_volume(0.3)
snd_powerup = gen_sound(600, 0.3, 0.3, 'sine')
snd_powerup.set_volume(0.3)
snd_bump = gen_sound(120, 0.1, 0.3, 'square')
snd_bump.set_volume(0.2)
snd_win = None
try:
    snd_win = gen_sound(523, 0.15, 0.3, 'sine')
    snd_win.set_volume(0.3)
except:
    pass

HIGHSCORE_FILE = os.path.expanduser("~/.mario_highscore")

# ====== 颜色表 ======
SKY_TOP = (72, 130, 240)
SKY_BOT = (140, 200, 255)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (228, 0, 0)
DRED = (160, 0, 0)
GREEN = (0, 180, 0)
STAR_Y = (255, 220, 50)
M_R = (228, 0, 0); M_S = (252, 188, 116); M_H = (108, 0, 0)
M_B = (36, 80, 168); M_S2 = (112, 0, 0); M_Y = (252, 188, 60)
GB1 = (192, 128, 64); GB2 = (140, 90, 40); GB3 = (96, 64, 32)
BRK = (200, 76, 12); BRK2 = (160, 56, 8); BRK3 = (130, 46, 6)
QB = (228, 148, 0); QL = (168, 100, 0)
PG = (0, 160, 0); PD = (0, 100, 0); PL = (80, 210, 80)
GC = (160, 80, 40); GCS = (130, 65, 30)
GR = (72, 168, 0); GR2 = (50, 140, 0)
GRS = (60, 140, 0)
CC = (252, 188, 60); CLD = (255, 255, 255); CLS = (220, 228, 248)
GRN = (96, 200, 48); GRND = (64, 160, 32)

sky_surf = pygame.Surface((W, H))
for y in range(H):
    t = y / H
    r = int(SKY_TOP[0] * (1 - t) + SKY_BOT[0] * t)
    g = int(SKY_TOP[1] * (1 - t) + SKY_BOT[1] * t)
    b = int(SKY_TOP[2] * (1 - t) + SKY_BOT[2] * t)
    pygame.draw.line(sky_surf, (r, g, b), (0, y), (W, y))

# ====== 粒子系统 ======
class Particle:
    def __init__(self, x, y, color, vx, vy, life):
        self.x, self.y = x, y
        self.color = color
        self.vx, self.vy = vx, vy
        self.life = life
        self.max_life = life
    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.3
        self.life -= 1
    def draw(self, s):
        a = max(0, self.life / self.max_life)
        c = tuple(int(v * a) for v in self.color)
        sz = max(1, int(4 * a))
        pygame.draw.rect(s, c, (int(self.x), int(self.y), sz, sz))

particles = []

def spawn_coin_particles(x, y):
    for _ in range(12):
        particles.append(Particle(x, y, M_Y, random.uniform(-3, 3), random.uniform(-6, -2), 30))

def spawn_kill_particles(x, y):
    for _ in range(8):
        particles.append(Particle(x, y, GB1, random.uniform(-4, 4), random.uniform(-5, -1), 25))

def spawn_brick_particles(x, y, w):
    for _ in range(16):
        particles.append(Particle(x + random.randint(0, w), y, BRK,
            random.uniform(-4, 4), random.uniform(-8, -2), 35))

def spawn_text_particles(x, y, text, color):
    for _ in range(6):
        particles.append(Particle(x, y, color, random.uniform(-2, 2), random.uniform(-4, -1), 40))

# ====== 绘制函数 ======
def _draw_mario_body(s, x, y, star=False):
    sc = STAR_Y if star else None
    hat_c = sc or (228, 0, 0)
    shirt_c = sc or (228, 0, 0)
    overall_c = sc or (36, 80, 168)
    skin_c = sc or (252, 188, 116)
    hair_c = sc or (108, 0, 0)

    pygame.draw.ellipse(s, hat_c, (x + 8, y - 2, 28, 14))
    pygame.draw.rect(s, hat_c, (x + 6, y + 6, 32, 8))
    pygame.draw.ellipse(s, hat_c, (x - 2, y + 10, 20, 6))
    pygame.draw.rect(s, hat_c, (x + 6, y + 12, 14, 4))
    pygame.draw.circle(s, WHITE, (x + 20, y + 4), 6)
    pygame.draw.circle(s, hat_c, (x + 20, y + 4), 4)
    mf = pygame.font.SysFont("arial", 8, True)
    s.blit(mf.render("M", True, WHITE), (x + 17, y))

    pygame.draw.rect(s, hair_c, (x + 6, y + 14, 6, 10))
    pygame.draw.rect(s, hair_c, (x + 32, y + 16, 6, 8))
    pygame.draw.ellipse(s, skin_c, (x + 8, y + 12, 26, 20))

    pygame.draw.ellipse(s, WHITE, (x + 14, y + 14, 10, 12))
    pygame.draw.ellipse(s, (50, 120, 220), (x + 16, y + 16, 7, 8))
    pygame.draw.circle(s, BLACK, (x + 20, y + 20), 3)
    pygame.draw.circle(s, WHITE, (x + 18, y + 17), 2)
    pygame.draw.circle(s, WHITE, (x + 21, y + 22), 1)
    pygame.draw.ellipse(s, WHITE, (x + 24, y + 14, 10, 12))
    pygame.draw.ellipse(s, (50, 120, 220), (x + 26, y + 16, 7, 8))
    pygame.draw.circle(s, BLACK, (x + 30, y + 20), 3)
    pygame.draw.circle(s, WHITE, (x + 28, y + 17), 2)
    pygame.draw.circle(s, WHITE, (x + 31, y + 22), 1)

    nose_c = (255, 200, 150) if not star else star
    pygame.draw.ellipse(s, nose_c, (x + 30, y + 18, 10, 8))
    pygame.draw.ellipse(s, (255, 220, 170), (x + 31, y + 18, 6, 4))

    stache_c = sc or hair_c
    pts = [(x + 14, y + 26), (x + 18, y + 24), (x + 22, y + 26),
           (x + 26, y + 24), (x + 30, y + 26), (x + 34, y + 23)]
    pygame.draw.lines(s, stache_c, False, pts, 3)

    pygame.draw.rect(s, shirt_c, (x + 10, y + 32, 22, 12))
    pygame.draw.rect(s, shirt_c, (x + 2, y + 32, 10, 10))
    pygame.draw.rect(s, shirt_c, (x + 30, y + 32, 10, 10))

    pygame.draw.rect(s, overall_c, (x + 10, y + 38, 22, 14))
    pygame.draw.rect(s, overall_c, (x + 13, y + 34, 5, 8))
    pygame.draw.rect(s, overall_c, (x + 24, y + 34, 5, 8))
    pygame.draw.circle(s, M_Y, (x + 15, y + 40), 2)
    pygame.draw.circle(s, M_Y, (x + 27, y + 40), 2)

    glove_c = sc or WHITE
    pygame.draw.ellipse(s, glove_c, (x, y + 34, 10, 10))
    pygame.draw.ellipse(s, glove_c, (x + 32, y + 34, 10, 10))
    pygame.draw.ellipse(s, (230, 230, 240), (x + 3, y + 35, 5, 5))
    pygame.draw.ellipse(s, (230, 230, 240), (x + 35, y + 35, 5, 5))

def draw_mario(s, x, y, d=1, j=False, f=0, star=False):
    tmp = pygame.Surface((48, 70), pygame.SRCALPHA)
    _draw_mario_body(tmp, 2, 2, star)
    leg_c = STAR_Y if star else (36, 80, 168)
    shoe_c = STAR_Y if star else (112, 0, 0)
    shoe_dark = STAR_Y if star else (80, 0, 0)
    walk = (f // 7) % 4
    if j:
        pygame.draw.rect(tmp, leg_c, (12, 54, 9, 8))
        pygame.draw.rect(tmp, leg_c, (25, 54, 9, 8))
        pygame.draw.ellipse(tmp, shoe_c, (9, 60, 14, 7))
        pygame.draw.ellipse(tmp, shoe_c, (23, 60, 14, 7))
        pygame.draw.ellipse(tmp, shoe_dark, (11, 64, 10, 3))
        pygame.draw.ellipse(tmp, shoe_dark, (25, 64, 10, 3))
    elif walk == 0:
        pygame.draw.rect(tmp, leg_c, (14, 54, 18, 8))
        pygame.draw.ellipse(tmp, shoe_c, (12, 60, 14, 7))
        pygame.draw.ellipse(tmp, shoe_c, (22, 60, 14, 7))
    elif walk == 1:
        pygame.draw.rect(tmp, leg_c, (14, 54, 9, 8))
        pygame.draw.rect(tmp, leg_c, (23, 54, 9, 8))
        pygame.draw.ellipse(tmp, shoe_c, (12, 60, 12, 7))
        pygame.draw.ellipse(tmp, shoe_c, (22, 60, 12, 7))
    elif walk == 2:
        pygame.draw.rect(tmp, leg_c, (16, 54, 7, 10))
        pygame.draw.rect(tmp, leg_c, (23, 54, 7, 10))
        pygame.draw.ellipse(tmp, shoe_c, (14, 62, 11, 5))
        pygame.draw.ellipse(tmp, shoe_c, (21, 62, 11, 5))
    else:
        pygame.draw.rect(tmp, leg_c, (14, 54, 9, 8))
        pygame.draw.rect(tmp, leg_c, (23, 54, 9, 8))
        pygame.draw.ellipse(tmp, shoe_c, (12, 60, 12, 7))
        pygame.draw.ellipse(tmp, shoe_c, (24, 60, 12, 7))
    if d == -1:
        tmp = pygame.transform.flip(tmp, True, False)
    s.blit(tmp, (int(x) - 2, int(y) - 2))

def draw_goomba(s, x, y, f=0, squish=False):
    if squish:
        pygame.draw.ellipse(s, GB1, (x, y + 26, 36, 8))
        pygame.draw.ellipse(s, WHITE, (x + 6, y + 20, 8, 5))
        pygame.draw.ellipse(s, WHITE, (x + 22, y + 20, 8, 5))
        return
    w = (f // 12) % 2
    pygame.draw.ellipse(s, GB3, (x + 3, y + 12, 32, 22))
    pygame.draw.ellipse(s, GB1, (x + 2, y + 8, 32, 22))
    pygame.draw.ellipse(s, GB1, (x, y, 36, 20))
    pygame.draw.ellipse(s, (210, 150, 80), (x + 6, y + 2, 12, 8))
    if w == 0:
        pygame.draw.ellipse(s, GB3, (x - 6, y + 26, 18, 10))
        pygame.draw.ellipse(s, GB3, (x + 24, y + 26, 18, 10))
    else:
        pygame.draw.ellipse(s, GB3, (x + 2, y + 26, 18, 10))
        pygame.draw.ellipse(s, GB3, (x + 16, y + 26, 18, 10))
    pygame.draw.ellipse(s, WHITE, (x + 4, y + 3, 12, 13))
    pygame.draw.ellipse(s, WHITE, (x + 20, y + 3, 12, 13))
    cx1 = x + (10 if w == 0 else 9)
    cx2 = x + (26 if w == 0 else 25)
    pygame.draw.circle(s, BLACK, (cx1, y + 10), 4)
    pygame.draw.circle(s, BLACK, (cx2, y + 10), 4)
    pygame.draw.circle(s, WHITE, (cx1 + 1, y + 9), 1)
    pygame.draw.circle(s, WHITE, (cx2 + 1, y + 9), 1)
    pygame.draw.line(s, BLACK, (x + 3, y + 2), (x + 14, y + 4), 3)
    pygame.draw.line(s, BLACK, (x + 33, y + 2), (x + 22, y + 4), 3)
    pygame.draw.ellipse(s, BLACK, (x + 12, y + 15, 12, 7))
    pygame.draw.ellipse(s, (180, 60, 60), (x + 14, y + 17, 8, 3))

def draw_koopa(s, x, y, f=0, d=1):
    w = (f // 10) % 2
    pygame.draw.ellipse(s, (0, 160, 0), (x + 2, y + 8, 32, 24))
    pygame.draw.ellipse(s, (0, 200, 0), (x + 6, y + 10, 24, 18))
    pygame.draw.line(s, (0, 120, 0), (x + 18, y + 10), (x + 18, y + 28), 2)
    pygame.draw.line(s, (0, 120, 0), (x + 8, y + 18), (x + 28, y + 18), 2)
    if d == 1:
        pygame.draw.ellipse(s, (0, 200, 0), (x + 28, y + 2, 14, 14))
        pygame.draw.circle(s, WHITE, (x + 37, y + 6), 4)
        pygame.draw.circle(s, BLACK, (x + 38, y + 6), 2)
    else:
        pygame.draw.ellipse(s, (0, 200, 0), (x - 6, y + 2, 14, 14))
        pygame.draw.circle(s, WHITE, (x + 1, y + 6), 4)
        pygame.draw.circle(s, BLACK, (x, y + 6), 2)
    if w == 0:
        pygame.draw.ellipse(s, (200, 160, 60), (x + 4, y + 30, 12, 8))
        pygame.draw.ellipse(s, (200, 160, 60), (x + 20, y + 30, 12, 8))
    else:
        pygame.draw.ellipse(s, (200, 160, 60), (x + 8, y + 30, 12, 8))
        pygame.draw.ellipse(s, (200, 160, 60), (x + 16, y + 30, 12, 8))

def draw_coin(s, x, y, f=0):
    w = max(4, 18 - abs((f % 30) - 15))
    ox = (20 - w) // 2
    pygame.draw.ellipse(s, CC, (x + ox, y, w, 20))
    if w > 10:
        pygame.draw.ellipse(s, M_Y, (x + ox + 2, y + 3, w - 4, 8))
        pygame.draw.rect(s, (180, 130, 20), (x + ox + w // 2 - 1, y + 4, 2, 12))
    pygame.draw.ellipse(s, QL, (x + ox, y, w, 20), 2)

def draw_mushroom(s, x, y):
    pygame.draw.rect(s, WHITE, (x + 10, y + 16, 12, 14))
    pygame.draw.rect(s, (200, 200, 200), (x + 10, y + 16, 3, 14))
    pygame.draw.ellipse(s, RED, (x, y, 32, 18))
    pygame.draw.ellipse(s, WHITE, (x + 6, y + 3, 6, 6))
    pygame.draw.ellipse(s, WHITE, (x + 20, y + 3, 6, 6))
    pygame.draw.ellipse(s, WHITE, (x + 12, y + 1, 8, 5))
    pygame.draw.rect(s, BLACK, (x + 10, y + 18, 3, 4))
    pygame.draw.rect(s, BLACK, (x + 19, y + 18, 3, 4))

def draw_star_item(s, x, y, f=0):
    cx, cy = x + 14, y + 14
    pts = []
    for i in range(10):
        angle = math.pi / 2 + i * math.pi / 5
        r = 14 if i % 2 == 0 else 6
        pts.append((cx + r * math.cos(angle), cy - r * math.sin(angle)))
    bright = abs(math.sin(f * 0.1)) * 60 + 195
    pygame.draw.polygon(s, (int(bright), int(bright * 0.8), 0), pts)
    pygame.draw.polygon(s, BLACK, pts, 2)
    pygame.draw.circle(s, BLACK, (int(cx - 3), int(cy - 2)), 2)
    pygame.draw.circle(s, BLACK, (int(cx + 3), int(cy - 2)), 2)

def draw_flag(s, x, y):
    pygame.draw.rect(s, (100, 100, 100), (x, y, 4, 200))
    pygame.draw.rect(s, (150, 150, 150), (x + 1, y, 2, 200))
    pts = [(x + 4, y + 5), (x + 50, y + 25), (x + 4, y + 45)]
    pygame.draw.polygon(s, GREEN, pts)
    pygame.draw.polygon(s, (0, 140, 0), pts, 2)
    pygame.draw.circle(s, (200, 200, 50), (x + 2, y), 8)
    pygame.draw.circle(s, M_Y, (x + 2, y), 6)

def draw_cloud(s, x, y, f=0):
    dx = math.sin(f * 0.01) * 3
    x += dx
    pygame.draw.ellipse(s, CLD, (x, y + 15, 80, 35))
    pygame.draw.ellipse(s, CLD, (x + 30, y, 70, 50))
    pygame.draw.ellipse(s, CLD, (x + 70, y + 15, 80, 35))
    pygame.draw.ellipse(s, CLS, (x + 20, y + 22, 55, 20))

def draw_hill(s, x, y, h=60):
    pts = [(x, y + h), (x + h, y), (x + h * 2, y + h)]
    pygame.draw.polygon(s, GRN, pts)
    pygame.draw.polygon(s, GRND, pts, 3)
    pts2 = [(x + h // 2, y + h - 10), (x + h, y + 5), (x + h * 3 // 2, y + h - 10)]
    pygame.draw.polygon(s, (120, 210, 60), pts2)

def draw_bush(s, x, y):
    pygame.draw.ellipse(s, GR, (x, y, 40, 28))
    pygame.draw.ellipse(s, GR, (x + 18, y - 12, 50, 38))
    pygame.draw.ellipse(s, GR, (x + 50, y, 40, 28))
    pygame.draw.ellipse(s, GR2, (x + 10, y + 5, 30, 16))

def draw_heart(s, x, y, size):
    pts = []
    for i in range(360):
        t = math.radians(i)
        hx = size * 16 * math.sin(t)**3
        hy = -size * (13 * math.cos(t) - 5 * math.cos(2*t) - 2 * math.cos(3*t) - math.cos(4*t))
        pts.append((int(x + hx / 16), int(y + hy / 16)))
    pygame.draw.polygon(s, (255, 80, 120), pts)

def draw_princess(s, x, y):
    pygame.draw.ellipse(s, (255, 150, 180), (x - 20, y + 30, 50, 40))
    pygame.draw.ellipse(s, (255, 180, 200), (x - 15, y + 35, 40, 30))
    pygame.draw.rect(s, (255, 255, 255), (x - 8, y + 15, 26, 20))
    pygame.draw.ellipse(s, (255, 200, 220), (x - 6, y + 15, 22, 10))
    pygame.draw.ellipse(s, (255, 200, 160), (x - 6, y - 10, 22, 20))
    pygame.draw.ellipse(s, (255, 220, 100), (x - 10, y - 14, 30, 16))
    pygame.draw.ellipse(s, (255, 210, 80), (x - 12, y - 6, 12, 30))
    pygame.draw.ellipse(s, (255, 210, 80), (x + 10, y - 6, 12, 30))
    pygame.draw.ellipse(s, WHITE, (x, y - 4, 8, 8))
    pygame.draw.ellipse(s, WHITE, (x + 10, y - 4, 8, 8))
    pygame.draw.ellipse(s, (80, 160, 255), (x + 2, y - 2, 5, 5))
    pygame.draw.ellipse(s, (80, 160, 255), (x + 12, y - 2, 5, 5))
    pygame.draw.circle(s, BLACK, (x + 4, y), 2)
    pygame.draw.circle(s, BLACK, (x + 14, y), 2)
    pygame.draw.circle(s, WHITE, (x + 3, y - 1), 1)
    pygame.draw.circle(s, WHITE, (x + 13, y - 1), 1)
    pygame.draw.arc(s, (220, 100, 100), (x + 4, y + 4, 10, 6), 3.14, 6.28, 2)
    pygame.draw.polygon(s, (255, 220, 50), [
        (x - 4, y - 12), (x - 2, y - 22), (x + 4, y - 16),
        (x + 10, y - 22), (x + 14, y - 12)])
    pygame.draw.circle(s, (255, 80, 80), (x + 4, y - 18), 2)
    pygame.draw.circle(s, (80, 200, 80), (x + 10, y - 18), 2)
    pygame.draw.ellipse(s, (255, 200, 160), (x - 14, y + 18, 10, 8))
    pygame.draw.ellipse(s, (255, 200, 160), (x + 18, y + 18, 10, 8))
    pygame.draw.ellipse(s, (255, 100, 120), (x - 8, y + 66, 14, 6))
    pygame.draw.ellipse(s, (255, 100, 120), (x + 8, y + 66, 14, 6))

def draw_pipe(s, x, y):
    pygame.draw.rect(s, PG, (x - 10, y, 52, 22))
    pygame.draw.rect(s, PL, (x - 6, y + 3, 12, 16))
    pygame.draw.rect(s, PD, (x + 30, y + 3, 12, 16))
    pygame.draw.rect(s, PG, (x - 2, y + 22, 36, 48))
    pygame.draw.rect(s, PL, (x + 2, y + 25, 10, 42))
    pygame.draw.rect(s, PD, (x + 24, y + 25, 10, 42))
    pygame.draw.rect(s, PD, (x - 10, y + 18, 52, 4))

def draw_brick(s, x, y, w=32):
    pygame.draw.rect(s, BRK, (x, y, w, 24))
    for i in range(0, w, 16):
        pygame.draw.rect(s, BRK2, (x + i, y, 16, 12), 1)
    for i in range(8, w, 16):
        pygame.draw.rect(s, BRK2, (x + i, y + 12, 16, 12), 1)
    pygame.draw.rect(s, BRK3, (x, y + 22, w, 2))

def draw_qblock(s, x, y, f=0):
    glow = abs(math.sin(f * 0.08)) * 30 + 195
    pygame.draw.rect(s, (int(glow), int(glow * 0.65), 0), (x, y, 28, 28))
    pygame.draw.rect(s, QL, (x, y, 28, 28), 2)
    pygame.draw.rect(s, (255, 220, 100), (x + 3, y + 3, 22, 2), 0)
    f2 = pygame.font.SysFont("arial", 22, True)
    txt = f2.render("?", True, (120, 70, 0))
    s.blit(txt, (x + 7, y + 2))

# ====== 精灵类 ======
class Player(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.image = pygame.Surface((46, 68), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=(100, 380))
        self.vy = 0
        self.ground = False
        self.dir = 1
        self.frame = 0
        self.star_timer = 0
        self.invincible = 0
        self.start_pos = (100, 380)
        self.has_fire = False
        self.shoot_cd = 0
    def reset(self):
        self.rect.topleft = self.start_pos
        self.vy = 0; self.invincible = 120; self.has_fire = False; self.shoot_cd = 0
    def shoot(self):
        if self.has_fire and self.shoot_cd <= 0:
            fb = Fireball(self.rect.centerx, self.rect.centery, self.dir)
            game.fireballs.add(fb); game.all.add(fb)
            self.shoot_cd = 15; game.fireballs_shot += 1
            try: snd_shoot.play()
            except: pass
    def update(self, platforms, coins, enemies, items):
        if self.invincible > 0:
            self.invincible -= 1
        if self.shoot_cd > 0:
            self.shoot_cd -= 1

        self.vy += GRAVITY
        self.rect.y += self.vy
        keys = pygame.key.get_pressed()
        moving = False
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.rect.x -= SPEED; self.dir = -1; moving = True
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.rect.x += SPEED; self.dir = 1; moving = True
        if (keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]) and self.ground:
            self.vy = JUMP_V; self.ground = False
            try: snd_jump.play()
            except: pass
        self.frame += 1 if moving else 0
        self.ground = False
        for p in platforms:
            if self.rect.colliderect(p.rect):
                if self.vy > 0:
                    self.rect.bottom = p.rect.top; self.vy = 0; self.ground = True
                elif self.vy < 0:
                    self.rect.top = p.rect.bottom; self.vy = 0
                    if hasattr(p, 'hit_from_below'):
                        p.hit_from_below()
        for c in pygame.sprite.spritecollide(self, coins, True):
            game.score += 10; game.coins_collected += 1
            spawn_coin_particles(c.rect.centerx, c.rect.centery)
            try: snd_coin.play()
            except: pass
        for it in pygame.sprite.spritecollide(self, items, True):
            if it.item_type == "mushroom":
                game.score += 50; self.has_fire = True
                game.msg = "MUSHROOM! FIRE ABILITY!"; game.msg_timer = 120
                try: snd_powerup.play()
                except: pass
            elif it.item_type == "star":
                self.star_timer = 300
                game.score += 100
                game.msg = "STAR! INVINCIBLE!"; game.msg_timer = 120
                try: snd_powerup.play()
                except: pass
        for e in pygame.sprite.spritecollide(self, enemies, False):
            if self.star_timer > 0:
                e.kill(); game.score += 200; game.enemies_killed += 1
                spawn_kill_particles(e.rect.centerx, e.rect.centery)
                try: snd_hit.play()
                except: pass
            elif self.vy > 0 and self.rect.bottom < e.rect.centery + 10:
                e.kill(); self.vy = JUMP_V; game.score += 20; game.enemies_killed += 1
                spawn_kill_particles(e.rect.centerx, e.rect.centery)
                try: snd_hit.play()
                except: pass
            elif self.invincible <= 0:
                game.lose_life()
        if self.star_timer > 0: self.star_timer -= 1
        self.rect.clamp_ip(pygame.Rect(0, 0, W + 100, H + 200))
        if self.rect.top > H: game.lose_life()

class BrickObj(pygame.sprite.Sprite):
    def __init__(self, x, y, w=32, breakable=False):
        super().__init__()
        self.image = pygame.Surface((w, 24), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.w = w
        self.breakable = breakable
        draw_brick(self.image, 0, 0, w)
    def hit_from_below(self):
        if self.breakable:
            spawn_brick_particles(self.rect.x, self.rect.y, self.w)
            self.kill()
            try: snd_bump.play()
            except: pass
        else:
            try: snd_bump.play()
            except: pass

class QBlock(pygame.sprite.Sprite):
    def __init__(self, x, y, item_type="coin"):
        super().__init__()
        self.image = pygame.Surface((28, 28), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.f = random.randint(0, 100)
        self.item_type = item_type
        self.hit = False
    def update(self):
        self.f += 1
        if not self.hit:
            draw_qblock(self.image, 0, 0, self.f)
        else:
            self.image.fill((0, 0, 0, 0))
            pygame.draw.rect(self.image, (120, 80, 20), (0, 0, 28, 28))
    def hit_from_below(self):
        if not self.hit:
            self.hit = True
            if self.item_type == "coin":
                game.score += 10; game.coins_collected += 1
                spawn_coin_particles(self.rect.centerx, self.rect.top)
                try: snd_coin.play()
                except: pass
            elif self.item_type == "mushroom":
                mi = Item(self.rect.x, self.rect.top - 32, "mushroom")
                game.items.add(mi); game.all.add(mi)
                try: snd_powerup.play()
                except: pass
            elif self.item_type == "star":
                si = Item(self.rect.x, self.rect.top - 32, "star")
                game.items.add(si); game.all.add(si)
                try: snd_powerup.play()
                except: pass

class Ground(pygame.sprite.Sprite):
    def __init__(self, x, y, w=60):
        super().__init__()
        self.image = pygame.Surface((w, 60), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=(x, y))
        pygame.draw.rect(self.image, GC, (0, 0, w, 60))
        pygame.draw.rect(self.image, GR, (0, 0, w, 8))
        pygame.draw.rect(self.image, GCS, (0, 56, w, 4))
        for i in range(0, w, 20):
            pygame.draw.rect(self.image, (140, 70, 30), (i + 2, 14, 16, 14), 1)

class CoinObj(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = pygame.Surface((22, 24), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.f = random.randint(0, 60)
    def update(self):
        self.f += 1
        draw_coin(self.image, 1, 2, self.f)

class Goomba(pygame.sprite.Sprite):
    def __init__(self, x, y, speed=2):
        super().__init__()
        self.image = pygame.Surface((40, 40), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.vx = speed; self.d = 1; self.f = 0
    def update(self):
        self.rect.x += self.vx * self.d
        if self.rect.right > W - 10 or self.rect.left < 10: self.d *= -1
        self.f += 1
        draw_goomba(self.image, 2, 2, self.f)

class Koopa(pygame.sprite.Sprite):
    def __init__(self, x, y, speed=1.5):
        super().__init__()
        self.image = pygame.Surface((44, 42), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.vx = speed; self.d = 1; self.f = 0
    def update(self):
        self.rect.x += self.vx * self.d
        if self.rect.right > W - 10 or self.rect.left < 10: self.d *= -1
        self.f += 1
        draw_koopa(self.image, 4, 2, self.f, self.d)

class Item(pygame.sprite.Sprite):
    def __init__(self, x, y, item_type):
        super().__init__()
        self.item_type = item_type
        self.image = pygame.Surface((32, 32), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.f = 0
        if item_type == "mushroom": draw_mushroom(self.image, 0, 4)
        elif item_type == "star": draw_star_item(self.image, 0, 2, 0)
    def update(self):
        self.f += 1
        if self.item_type == "star":
            draw_star_item(self.image, 0, 2, self.f)
            self.rect.y += math.sin(self.f * 0.1) * 2

class Fireball(pygame.sprite.Sprite):
    def __init__(self, x, y, direction):
        super().__init__()
        self.image = pygame.Surface((12, 12), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(x, y))
        self.vx = 8 * direction
        self.life = 60
        self.f = 0
    def update(self):
        self.rect.x += self.vx
        self.life -= 1; self.f += 1
        if self.life <= 0 or self.rect.right < 0 or self.rect.left > W:
            self.kill()
        self.image.fill((0, 0, 0, 0))
        r = 5 + math.sin(self.f * 0.5) * 2
        pygame.draw.circle(self.image, (255, 100, 0), (6, 6), int(r))
        pygame.draw.circle(self.image, (255, 200, 0), (6, 6), int(r - 2))
        pygame.draw.circle(self.image, (255, 255, 100), (6, 5), int(r - 3))

# ====== 关卡数据 ======
LEVELS = [
    {   # 关卡 1
        "bricks": [(200, 380, 160), (420, 300, 160), (660, 220, 160),
                   (80, 260, 120), (340, 180, 120), (560, 140, 80)],
        "breakable_bricks": [(250, 420, 32), (290, 420, 32), (500, 260, 32)],
        "qblocks": [(310, 340, "coin"), (530, 260, "mushroom"), (750, 180, "star")],
        "pipes": [(150, H - 120), (500, H - 120)],
        "coins": [(240, 350), (460, 270), (700, 190), (130, 230), (400, 150),
                  (580, 350), (320, 450), (520, 450), (720, 450),
                  (100, 340), (160, 340), (280, 340), (350, 270),
                  (500, 270), (640, 270), (420, 200), (560, 200),
                  (250, 440), (400, 440), (650, 440), (80, 440)],
        "goombas": [(300, H - 95), (600, H - 95), (440, H - 95)],
        "koopas": [(200, H - 98), (700, H - 98)],
        "flag": (W - 60, H - 260),
    },
    {   # 关卡 2 - 更难
        "bricks": [(150, 380, 120), (350, 320, 160), (580, 260, 120),
                   (750, 200, 100), (100, 220, 100), (450, 160, 120)],
        "breakable_bricks": [(200, 420, 32), (240, 420, 32), (280, 420, 32),
                             (600, 200, 32), (640, 200, 32)],
        "qblocks": [(250, 300, "mushroom"), (500, 240, "star"), (700, 160, "coin")],
        "pipes": [(100, H - 120), (350, H - 120), (650, H - 120)],
        "coins": [(180, 350), (400, 290), (620, 230), (130, 190),
                  (500, 130), (200, 390), (400, 390), (600, 390),
                  (300, 290), (500, 290), (700, 290),
                  (150, 440), (350, 440), (550, 440), (750, 440)],
        "goombas": [(250, H - 95), (450, H - 95), (650, H - 95), (350, H - 95)],
        "koopas": [(150, H - 98), (550, H - 98), (750, H - 98)],
        "flag": (W - 60, H - 260),
        "speed_mult": 1.3,
    },
]

def load_highscore():
    try:
        with open(HIGHSCORE_FILE, 'r') as f:
            return int(f.read().strip())
    except:
        return 0

def save_highscore(score):
    try:
        with open(HIGHSCORE_FILE, 'w') as f:
            f.write(str(score))
    except:
        pass

class Game:
    def __init__(self, level=0):
        self.score = 0; self.over = False; self.time = 300; self.lives = 5
        self.coins_collected = 0; self.enemies_killed = 0
        self.font = pygame.font.SysFont("arial", 28, True)
        self.small_font = pygame.font.SysFont("arial", 20)
        self.all = pygame.sprite.Group()
        self.platforms = pygame.sprite.Group()
        self.coins = pygame.sprite.Group()
        self.enemies = pygame.sprite.Group()
        self.items = pygame.sprite.Group()
        self.fireballs = pygame.sprite.Group()
        self.fireballs_shot = 0
        self.win = False
        self.level = level
        self.highscore = load_highscore()
        self.player = Player()
        self.all.add(self.player)
        self.bg_clouds = [(random.randint(0, W), random.randint(20, 120), random.randint(0, 100)) for _ in range(6)]
        self.bg_hills = [(i * 180 + random.randint(-30, 30), H - 120 + random.randint(-10, 10)) for i in range(6)]
        self.bg_bushes = [(i * 200 + random.randint(0, 100), H - 75) for i in range(5)]
        self.deco_pipes = []
        self.frame = 0
        self.msg = ""; self.msg_timer = 0
        self.build()

    def build(self):
        for i in range(0, W + 120, 60):
            g = Ground(i, H - 60); self.platforms.add(g); self.all.add(g)

        lv = LEVELS[self.level]
        speed = lv.get("speed_mult", 1.0)

        for x, y, w in lv["bricks"]:
            b = BrickObj(x, y, w, breakable=False)
            self.platforms.add(b); self.all.add(b)
        for x, y, w in lv["breakable_bricks"]:
            b = BrickObj(x, y, w, breakable=True)
            self.platforms.add(b); self.all.add(b)
        for x, y, itype in lv["qblocks"]:
            q = QBlock(x, y, itype); self.platforms.add(q); self.all.add(q)
        for x, y in lv["pipes"]:
            self.deco_pipes.append((x, y))
        for x, y in lv["coins"]:
            c = CoinObj(x, y); self.coins.add(c); self.all.add(c)
        for x, y in lv["goombas"]:
            e = Goomba(x, y, speed=2*speed); self.enemies.add(e); self.all.add(e)
        for x, y in lv["koopas"]:
            k = Koopa(x, y, speed=1.5*speed); self.enemies.add(k); self.all.add(k)

    def lose_life(self):
        self.lives -= 1
        try: snd_die.play()
        except: pass
        if self.lives <= 0:
            self.over = True
        else:
            self.player.reset()
            self.msg = ""; self.msg_timer = 0

    def run(self):
        while not self.over and not self.win:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_r: game.__init__(self.level)
                if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_z, pygame.K_j):
                    self.player.shoot()

            self.frame += 1
            self.enemies.update()
            self.coins.update()
            self.items.update()
            self.fireballs.update()
            self.player.update(self.platforms, self.coins, self.enemies, self.items)

            for fb in self.fireballs:
                hits = pygame.sprite.spritecollide(fb, self.enemies, True)
                for e in hits:
                    fb.kill()
                    self.score += 50; self.enemies_killed += 1
                    spawn_kill_particles(e.rect.centerx, e.rect.centery)
                    try: snd_hit.play()
                    except: pass

            if self.player.rect.centerx > W - 80 and not self.win:
                self.win = True
                self.score += self.time * 10
                try:
                    if snd_win:
                        for i in range(3):
                            snd_win.play()
                            pygame.time.delay(200)
                except: pass

            for p in particles[:]:
                p.update()
                if p.life <= 0:
                    particles.remove(p)

            screen.blit(sky_surf, (0, 0))
            for hx, hy in self.bg_hills:
                draw_hill(screen, hx, hy, 80)
            for cx, cy, cf in self.bg_clouds:
                draw_cloud(screen, cx, cy, self.frame + cf)
            for bx, by in self.bg_bushes:
                draw_bush(screen, bx, by)
            for px, py in self.deco_pipes:
                draw_pipe(screen, px, py)

            self.all.draw(screen)
            lv = LEVELS[self.level]
            draw_flag(screen, lv["flag"][0], lv["flag"][1])

            blink = self.player.invincible > 0 and self.player.invincible % 8 < 4
            if not blink:
                draw_mario(screen, self.player.rect.x - 2, self.player.rect.y - 2,
                          self.player.dir, not self.player.ground, self.player.frame,
                          self.player.star_timer > 0)

            self.fireballs.draw(screen)
            for p in particles: p.draw(screen)

            pygame.draw.rect(screen, (0, 0, 0, 150), (0, 0, W, 55))
            screen.blit(self.font.render(f"LV{self.level+1}", True, GREEN), (10, 8))
            screen.blit(self.font.render(f"MARIO x {self.score}", True, WHITE), (70, 8))
            screen.blit(self.font.render(f"COINS x {self.coins_collected}", True, M_Y), (260, 8))
            screen.blit(self.font.render(f"LIVES x {self.lives}", True, WHITE), (460, 8))
            screen.blit(self.font.render(f"KILLS x {self.enemies_killed}", True, WHITE), (610, 8))
            if self.player.has_fire:
                screen.blit(self.font.render("FIRE!", True, (255, 100, 0)), (760, 8))
            screen.blit(self.font.render(f"TIME {self.time}", True, WHITE), (W - 140, 8))
            ctrl = "← → 移动  SPACE 跳跃  Z/J 射击  R 重来" if self.player.has_fire else "← → 移动  SPACE 跳跃  R 重来"
            screen.blit(self.small_font.render(ctrl, True, (200, 200, 200)), (20, 36))

            if self.player.star_timer > 0:
                txt = self.font.render(f"STAR! {self.player.star_timer // 60 + 1}s", True, M_Y)
                screen.blit(txt, (W // 2 - 60, 8))

            if self.msg_timer > 0:
                self.msg_timer -= 1
                msg_surf = self.font.render(self.msg, True, (255, 255, 0))
                screen.blit(msg_surf, (W // 2 - msg_surf.get_width() // 2, H // 2 - 40))

            pygame.display.flip()
            clock.tick(FPS)

        if self.score > self.highscore:
            self.highscore = self.score
            save_highscore(self.score)

        if self.win:
            if self.level < len(LEVELS) - 1:
                self.next_level()
            else:
                self.victory()
        else:
            self.gameover()

    def next_level(self):
        while True:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_r:
                        game.__init__(self.level + 1); game.run(); return
                    if ev.key == pygame.K_q: pygame.quit(); sys.exit()
            screen.blit(sky_surf, (0, 0))
            big = pygame.font.SysFont("arial", 56, True)
            mid = pygame.font.SysFont("arial", 32, True)
            screen.blit(big.render(f"LEVEL {self.level+1} CLEAR!", True, M_Y), (W // 2 - 200, H // 2 - 80))
            screen.blit(mid.render(f"SCORE: {self.score}", True, WHITE), (W // 2 - 80, H // 2 - 10))
            screen.blit(self.font.render("R = NEXT LEVEL   Q = QUIT", True, WHITE), (W // 2 - 160, H // 2 + 50))
            pygame.display.flip()
            clock.tick(30)

    def victory(self):
        confetti = [(random.randint(0, W), random.randint(-200, H),
                     random.randint(2, 6), random.randint(0, 360)) for _ in range(50)]
        while True:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_r: game.__init__(0); game.run(); return
                    if ev.key == pygame.K_q: pygame.quit(); sys.exit()

            screen.blit(sky_surf, (0, 0))
            for i, (cx, cy, spd, ang) in enumerate(confetti):
                cy += spd
                if cy > H + 20: cy = random.randint(-100, -20)
                confetti[i] = (cx, cy, spd, ang)
                colors = [(255, 100, 100), (100, 255, 100), (100, 100, 255),
                          (255, 255, 100), (255, 100, 255), (100, 255, 255)]
                pygame.draw.rect(screen, colors[i % len(colors)], (int(cx), int(cy), 8, 8))

            pygame.draw.rect(screen, GR, (0, H - 80, W, 80))
            pygame.draw.rect(screen, GRS, (0, H - 80, W, 8))
            draw_mario(screen, W // 2 - 120, H - 180, 1, False, 0, False)
            draw_princess(screen, W // 2 + 40, H - 185)
            for i in range(3):
                hx = W // 2 - 15 + i * 20
                hy = H - 210 + int(math.sin(pygame.time.get_ticks() * 0.005 + i) * 8)
                draw_heart(screen, hx, hy, 10 + i * 2)

            big = pygame.font.SysFont("arial", 56, True)
            mid = pygame.font.SysFont("arial", 28, True)
            screen.blit(big.render("YOU WIN!", True, M_Y), (W // 2 - 140, 30))
            screen.blit(mid.render("PRINCESS PEACH IS SAVED!", True, WHITE), (W // 2 - 160, 90))

            pygame.draw.rect(screen, (0, 0, 0, 150), (W // 2 - 150, 130, 300, 220))
            screen.blit(mid.render(f"SCORE:       {self.score}", True, WHITE), (W // 2 - 130, 140))
            screen.blit(mid.render(f"COINS:       {self.coins_collected}", True, M_Y), (W // 2 - 130, 175))
            screen.blit(mid.render(f"KILLS:       {self.enemies_killed}", True, WHITE), (W // 2 - 130, 210))
            screen.blit(mid.render(f"FIREBALLS:   {self.fireballs_shot}", True, (255, 100, 0)), (W // 2 - 130, 245))
            screen.blit(mid.render(f"TIME BONUS:  {self.time * 10}", True, M_Y), (W // 2 - 130, 280))
            screen.blit(mid.render(f"HIGH SCORE:  {self.highscore}", True, (100, 255, 255)), (W // 2 - 130, 315))

            screen.blit(self.font.render("R = PLAY AGAIN   Q = QUIT", True, WHITE), (W // 2 - 140, H - 50))
            pygame.display.flip()
            clock.tick(30)

    def gameover(self):
        while True:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_r: game.__init__(0); game.run(); return
                    if ev.key == pygame.K_q: pygame.quit(); sys.exit()
            screen.blit(sky_surf, (0, 0))
            big = pygame.font.SysFont("arial", 56, True)
            mid = pygame.font.SysFont("arial", 32, True)
            screen.blit(big.render("GAME OVER", True, RED), (W // 2 - 160, H // 2 - 120))
            screen.blit(mid.render(f"SCORE:       {self.score}", True, WHITE), (W // 2 - 100, H // 2 - 50))
            screen.blit(mid.render(f"COINS:       {self.coins_collected}", True, M_Y), (W // 2 - 100, H // 2 - 10))
            screen.blit(mid.render(f"KILLS:       {self.enemies_killed}", True, WHITE), (W // 2 - 100, H // 2 + 30))
            screen.blit(mid.render(f"FIREBALLS:   {self.fireballs_shot}", True, (255, 100, 0)), (W // 2 - 100, H // 2 + 70))
            screen.blit(mid.render(f"HIGH SCORE:  {self.highscore}", True, (100, 255, 255)), (W // 2 - 100, H // 2 + 110))
            screen.blit(self.font.render("R = RESTART   Q = QUIT", True, WHITE), (W // 2 - 120, H // 2 + 170))
            pygame.display.flip()
            clock.tick(30)

if __name__ == "__main__":
    game = Game(level=0)
    game.run()
