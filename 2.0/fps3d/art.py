"""程序化生成的美术资源：墙壁、敌人、Boss、道具、特效贴图。"""
import pygame, math, random
from settings import TEX, W, H, DARK_STEPS

# ============================ 墙壁纹理 ============================
def _brick():
    s = pygame.Surface((TEX, TEX))
    s.fill((55, 40, 32))
    bh, bw = 16, 32
    for row in range(TEX // bh):
        off = (bw // 2) if row % 2 else 0
        for col in range(-1, TEX // bw + 1):
            x, y = col * bw + off, row * bh
            base = random.randint(110, 145)
            pygame.draw.rect(s, (base, base - 25, base - 45), (x + 2, y + 2, bw - 3, bh - 3))
            pygame.draw.line(s, (base + 30, base + 5, base - 15), (x + 2, y + 2), (x + bw - 2, y + 2))
    return s

def _blue():
    s = pygame.Surface((TEX, TEX))
    s.fill((25, 35, 65))
    for y in range(0, TEX, 8):
        for x in range(0, TEX, 8):
            v = random.randint(40, 75)
            pygame.draw.rect(s, (v // 2, v, v + 25), (x + 1, y + 1, 6, 6))
            pygame.draw.line(s, (v + 35, v + 55, v + 75), (x + 1, y + 1), (x + 7, y + 1))
    return s

def _wood():
    s = pygame.Surface((TEX, TEX))
    s.fill((85, 55, 28))
    for y in range(0, TEX, 16):
        v = random.randint(80, 115)
        pygame.draw.rect(s, (v, v - 30, v - 60), (0, y + 1, TEX, 14))
        for _ in range(6):
            x = random.randint(0, TEX - 1)
            y0 = y + random.randint(2, 12)
            pygame.draw.line(s, (max(0, v - 30), max(0, v - 55), max(0, v - 80)),
                             (x, y0), (min(TEX - 1, x + 3), y0 + 1))
    return s

def _emblem():
    """青天白日徽记墙 —— 替代旧版人物画像"""
    s = pygame.Surface((TEX, TEX))
    s.fill((18, 34, 78))
    pygame.draw.rect(s, (190, 165, 85), (2, 2, TEX - 4, TEX - 4), 2)
    pygame.draw.rect(s, (70, 95, 155), (6, 6, TEX - 12, TEX - 12), 1)
    cx = cy = TEX // 2
    for i in range(12):
        a = i * math.pi / 6.0
        x2 = cx + math.cos(a) * 21
        y2 = cy + math.sin(a) * 21
        pygame.draw.line(s, (235, 238, 248), (cx, cy), (int(x2), int(y2)), 4)
    pygame.draw.circle(s, (245, 247, 255), (cx, cy), 12)
    pygame.draw.circle(s, (24, 62, 145), (cx, cy), 8)
    pygame.draw.circle(s, (235, 238, 248), (cx, cy), 3)
    return s

def _gold_wall():
    s = pygame.Surface((TEX, TEX))
    s.fill((72, 34, 32))
    for i in range(0, TEX, 8):
        v = 55 + (i // 8) % 2 * 16
        pygame.draw.rect(s, (v, 26, 27), (0, i, TEX, 4))
    pygame.draw.rect(s, (188, 146, 62), (3, 3, TEX - 6, TEX - 6), 3)
    pygame.draw.rect(s, (120, 82, 30), (9, 9, TEX - 18, TEX - 18), 1)
    pygame.draw.circle(s, (210, 170, 72), (32, 32), 11, 2)
    pygame.draw.line(s, (210, 170, 72), (10, 54), (54, 10), 2)
    pygame.draw.line(s, (210, 170, 72), (10, 10), (54, 54), 2)
    return s

def _marble():
    s = pygame.Surface((TEX, TEX))
    s.fill((78, 82, 92))
    for _ in range(16):
        x0 = random.randint(0, TEX)
        y0 = random.randint(0, TEX)
        pygame.draw.line(s, (55, 58, 68), (x0, y0),
                         (min(TEX, x0 + random.randint(8, 25)), min(TEX, y0 + random.randint(8, 25))), 1)
    pygame.draw.rect(s, (100, 104, 116), (0, 0, TEX, 4))
    return s

def _door():
    s = pygame.Surface((TEX, TEX))
    s.fill((95, 65, 35))
    pygame.draw.rect(s, (55, 35, 15), (2, 2, TEX - 4, TEX - 4), 3)
    pygame.draw.rect(s, (140, 100, 50), (10, 10, TEX - 20, TEX - 20), 2)
    pygame.draw.circle(s, (210, 175, 50), (TEX - 14, TEX // 2), 4)
    for y in (12, TEX - 12):
        pygame.draw.rect(s, (55, 55, 65), (4, y - 3, 8, 6))
    return s

def _locked_door(col):
    s = _door().copy()
    pygame.draw.rect(s, (55, 60, 68), (22, 18, 20, 30))
    pygame.draw.rect(s, col, (24, 20, 16, 26), 2)
    pygame.draw.circle(s, col, (32, 32), 4)
    pygame.draw.rect(s, col, (30, 36, 4, 7))
    return s

WALL_BASE = {
    '#': _brick(), 'B': _blue(), 'W': _wood(),
    'H': _emblem(), 'G': _gold_wall(), 'M': _marble(),
    'D': _door(),
    '1': _locked_door((225, 185, 55)),
    '2': _locked_door((205, 205, 220)),
}

def _darken(surf, f):
    v = max(0, min(255, int(255 * f)))
    t = surf.copy()
    t.fill((v, v, v), special_flags=pygame.BLEND_MULT)
    return t

WALL_VARIANTS = {
    ch: [_darken(tex, 1.0 - 0.85 * (i / (DARK_STEPS - 1))) for i in range(DARK_STEPS)]
    for ch, tex in WALL_BASE.items()
}
WALL_CHARS = set(WALL_BASE.keys())

# ============================ 精灵 ============================
ENEMY_PALETTE = {
    'guard': ((105, 110, 90), (65, 70, 55), (45, 45, 40)),
    'ss':    ((70, 80, 145), (45, 55, 105), (30, 35, 65)),
    'elite': ((165, 60, 60), (120, 40, 40), (75, 30, 30)),
}

def _enemy_sprite(kind, frame=0):
    shirt, pants, boots = ENEMY_PALETTE[kind]
    s = pygame.Surface((64, 96), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (0, 0, 0, 80), (14, 86, 36, 8))
    swing = 2 if frame else -2
    pygame.draw.rect(s, pants, (20, 58 + (0 if frame else 1), 11, 28))
    pygame.draw.rect(s, pants, (33, 58 + (1 if frame else 0), 11, 29))
    pygame.draw.rect(s, boots, (16, 86 - (0 if frame else 2), 16, 9))
    pygame.draw.rect(s, boots, (32, 86 - (2 if frame else 0), 16, 9))
    pygame.draw.rect(s, shirt, (18, 30, 28, 30))
    pygame.draw.rect(s, (40, 30, 20), (18, 54, 28, 6))
    pygame.draw.rect(s, shirt, (9, 32 + swing, 10, 24))
    pygame.draw.rect(s, shirt, (45, 32 - swing, 10, 24))
    pygame.draw.circle(s, (215, 175, 135), (14, 58 + swing), 5)
    pygame.draw.circle(s, (215, 175, 135), (50, 58 - swing), 5)
    head_y = 21 + (1 if frame else 0)
    pygame.draw.circle(s, (215, 175, 135), (32, head_y), 11)
    if kind == 'elite':
        pygame.draw.ellipse(s, (30, 30, 30), (16, 4, 32, 22))
        pygame.draw.rect(s, (30, 30, 30), (13, 14, 38, 8))
    elif kind == 'ss':
        pygame.draw.ellipse(s, (35, 40, 70), (17, 5, 30, 20))
        pygame.draw.rect(s, (35, 40, 70), (14, 14, 36, 7))
    else:
        pygame.draw.ellipse(s, (80, 85, 70), (18, 6, 28, 20))
        pygame.draw.rect(s, (80, 85, 70), (15, 15, 34, 6))
    pygame.draw.circle(s, (30, 30, 30), (28, head_y), 1)
    pygame.draw.circle(s, (30, 30, 30), (36, head_y), 1)
    pygame.draw.rect(s, (60, 40, 25), (38, 38, 24, 5))
    pygame.draw.rect(s, (50, 50, 58), (28, 42, 16, 6))
    return s

def _dead_sprite(kind):
    shirt, pants, boots = ENEMY_PALETTE[kind]
    s = pygame.Surface((64, 96), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (140, 20, 20), (10, 82, 44, 10))
    pygame.draw.rect(s, pants, (10, 68, 40, 14))
    pygame.draw.rect(s, shirt, (14, 58, 30, 12))
    pygame.draw.circle(s, (215, 175, 135), (52, 66), 10)
    return s

ENEMY_IMGS = {k: [_enemy_sprite(k, 0), _enemy_sprite(k, 1)] for k in ('guard', 'ss', 'elite')}
DEAD_IMGS = {k: _dead_sprite(k) for k in ('guard', 'ss', 'elite')}

def _boss_sprite(rage=False, dead=False):
    """原创最终 Boss：光头军人（96x128），军装 + 指挥刀。"""
    s = pygame.Surface((96, 128), pygame.SRCALPHA)
    skin = (228, 186, 145)
    if dead:
        pygame.draw.ellipse(s, (0, 0, 0, 90), (8, 112, 80, 12))
        pygame.draw.ellipse(s, (110, 25, 25), (10, 106, 76, 12))
        pygame.draw.rect(s, (48, 52, 38), (18, 94, 56, 16))
        pygame.draw.rect(s, (36, 30, 24), (16, 104, 20, 12))
        pygame.draw.circle(s, skin, (72, 94), 13)
        pygame.draw.arc(s, (40, 30, 25), (63, 87, 18, 10), 0.2, 2.4, 2)
        pygame.draw.line(s, (205, 210, 220), (24, 112), (82, 118), 3)
        return s

    uni = (96, 48, 44) if rage else (72, 84, 54)
    uni_dark = (72, 32, 32) if rage else (52, 62, 40)
    uni_light = (126, 66, 58) if rage else (98, 110, 72)

    pygame.draw.ellipse(s, (0, 0, 0, 90), (12, 114, 72, 12))
    # 腿 / 马靴
    pygame.draw.rect(s, (46, 50, 36), (30, 84, 14, 30))
    pygame.draw.rect(s, (46, 50, 36), (52, 84, 14, 30))
    pygame.draw.rect(s, (38, 30, 24), (25, 110, 22, 14))
    pygame.draw.rect(s, (38, 30, 24), (49, 110, 22, 14))
    # 躯干
    pygame.draw.polygon(s, uni, [(23, 44), (73, 44), (80, 84), (16, 84)])
    pygame.draw.polygon(s, uni_dark, [(60, 44), (73, 44), (80, 84), (58, 84)])
    pygame.draw.polygon(s, uni_light, [(23, 44), (30, 44), (25, 84), (16, 84)])
    # 腰带
    pygame.draw.rect(s, (48, 33, 20), (17, 78, 62, 9))
    pygame.draw.rect(s, (218, 178, 66), (41, 79, 14, 7))
    pygame.draw.circle(s, (250, 215, 100), (48, 82), 3)
    # 高领 / 红色领章
    pygame.draw.polygon(s, (36, 42, 30), [(38, 42), (48, 56), (58, 42)])
    pygame.draw.rect(s, (152, 38, 38), (35, 45, 8, 9))
    pygame.draw.rect(s, (152, 38, 38), (53, 45, 8, 9))
    pygame.draw.rect(s, (215, 178, 68), (35, 45, 8, 2))
    pygame.draw.rect(s, (215, 178, 68), (53, 45, 8, 2))
    # 肩章
    pygame.draw.rect(s, (220, 182, 72), (13, 44, 18, 7))
    pygame.draw.rect(s, (220, 182, 72), (65, 44, 18, 7))
    pygame.draw.line(s, (150, 115, 35), (13, 51), (31, 51), 2)
    pygame.draw.line(s, (150, 115, 35), (65, 51), (83, 51), 2)
    # 手臂
    pygame.draw.rect(s, uni_dark, (7, 50, 14, 33))
    pygame.draw.rect(s, uni_dark, (75, 50, 14, 33))
    # 指挥刀
    pygame.draw.line(s, (78, 84, 38), (72, 88), (82, 74), 4)
    pygame.draw.line(s, (222, 228, 238), (82, 76), (94, 31), 4)
    pygame.draw.line(s, (250, 252, 255), (83, 75), (93, 34), 1)
    pygame.draw.circle(s, (226, 186, 72), (76, 82), 7)
    pygame.draw.circle(s, (160, 120, 36), (76, 82), 3)
    # 白手套
    pygame.draw.circle(s, (238, 238, 230), (14, 84), 7)
    pygame.draw.circle(s, (238, 238, 230), (81, 84), 7)
    # 光头
    pygame.draw.circle(s, skin, (48, 26), 19)
    pygame.draw.circle(s, (238, 198, 155), (54, 21), 12)
    pygame.draw.circle(s, (208, 162, 122), (39, 30), 9)
    pygame.draw.circle(s, skin, (28, 28), 5)
    pygame.draw.circle(s, skin, (68, 28), 5)
    # 眉眼 / 鼻子 / 胡须
    pygame.draw.line(s, (58, 42, 32), (36, 22), (44, 21), 3)
    pygame.draw.line(s, (58, 42, 32), (52, 21), (60, 22), 3)
    pygame.draw.circle(s, (30, 25, 22), (40, 27), 2)
    pygame.draw.circle(s, (30, 25, 22), (56, 27), 2)
    pygame.draw.line(s, (175, 130, 100), (48, 27), (46, 34), 2)
    pygame.draw.line(s, (56, 40, 32), (42, 37), (54, 37), 2)
    pygame.draw.line(s, (110, 55, 45), (44, 42), (52, 42), 2)
    # 勋章
    pygame.draw.rect(s, (210, 175, 60), (28, 58, 6, 6))
    pygame.draw.rect(s, (190, 60, 50), (36, 60, 5, 5))
    pygame.draw.rect(s, (90, 130, 200), (28, 67, 5, 5))
    pygame.draw.rect(s, (220, 220, 220), (36, 54, 3, 10))
    if rage:
        pygame.draw.circle(s, (255, 70, 45), (40, 27), 4, 1)
        pygame.draw.circle(s, (255, 70, 45), (56, 27), 4, 1)
        pygame.draw.line(s, (255, 80, 50), (28, 36), (22, 40), 2)
    return s

BOSS_NORMAL = _boss_sprite(False)
BOSS_RAGE = _boss_sprite(True)
BOSS_DEAD = _boss_sprite(False, True)

def _aura_image():
    s = pygame.Surface((96, 96), pygame.SRCALPHA)
    for r in range(46, 0, -2):
        a = int(70 * (1 - r / 46.0) ** 1.7)
        pygame.draw.circle(s, (255, 45, 35, a), (48, 48), r)
    return s

BOSS_AURA = _aura_image()

def _orb_image(color):
    s = pygame.Surface((32, 32), pygame.SRCALPHA)
    for r in range(15, 0, -1):
        a = int(210 * (1 - r / 15.0) ** 1.6) + 18
        pygame.draw.circle(s, (color[0], color[1], color[2], min(255, a)), (16, 16), r)
    pygame.draw.circle(s, (255, 255, 230, 230), (16, 16), 3)
    return s

PROJECTILE_IMG = _orb_image((255, 120, 40))

def _medkit():
    s = pygame.Surface((40, 40), pygame.SRCALPHA)
    pygame.draw.rect(s, (235, 235, 235), (4, 10, 32, 26))
    pygame.draw.rect(s, (200, 40, 40), (4, 10, 32, 26), 2)
    pygame.draw.rect(s, (200, 40, 40), (18, 16, 4, 14))
    pygame.draw.rect(s, (200, 40, 40), (13, 21, 14, 4))
    return s

def _ammo():
    s = pygame.Surface((40, 40), pygame.SRCALPHA)
    pygame.draw.rect(s, (75, 75, 55), (4, 18, 32, 16))
    pygame.draw.rect(s, (130, 110, 45), (6, 20, 28, 4))
    for i in range(4):
        x = 7 + i * 7
        pygame.draw.rect(s, (210, 175, 55), (x, 8, 4, 12))
        pygame.draw.polygon(s, (230, 200, 100), [(x, 8), (x + 4, 8), (x + 2, 4)])
    return s

def _treasure():
    s = pygame.Surface((40, 40), pygame.SRCALPHA)
    pygame.draw.rect(s, (200, 160, 30), (17, 4, 6, 32))
    pygame.draw.rect(s, (200, 160, 30), (8, 12, 24, 6))
    pygame.draw.rect(s, (255, 220, 80), (18, 5, 4, 30))
    pygame.draw.rect(s, (255, 220, 80), (9, 13, 22, 4))
    return s

def _gold_key():
    s = pygame.Surface((24, 24), pygame.SRCALPHA)
    pygame.draw.circle(s, (220, 180, 50), (8, 12), 6)
    pygame.draw.circle(s, (60, 45, 15), (8, 12), 3)
    pygame.draw.rect(s, (220, 180, 50), (13, 10, 9, 4))
    pygame.draw.rect(s, (220, 180, 50), (19, 10, 3, 8))
    return s

def _silver_key():
    s = pygame.Surface((24, 24), pygame.SRCALPHA)
    pygame.draw.circle(s, (200, 200, 215), (8, 12), 6)
    pygame.draw.circle(s, (55, 55, 65), (8, 12), 3)
    pygame.draw.rect(s, (200, 200, 215), (13, 10, 9, 4))
    pygame.draw.rect(s, (200, 200, 215), (19, 10, 3, 8))
    return s

def _weapon_smg():
    s = pygame.Surface((40, 40), pygame.SRCALPHA)
    pygame.draw.line(s, (72, 76, 84), (3, 15), (12, 19), 2)
    pygame.draw.line(s, (72, 76, 84), (3, 25), (12, 22), 2)
    pygame.draw.rect(s, (62, 66, 74), (12, 15, 23, 9))
    pygame.draw.rect(s, (96, 102, 112), (14, 17, 17, 3))
    pygame.draw.rect(s, (36, 38, 44), (33, 18, 6, 3))
    pygame.draw.polygon(s, (44, 47, 53), [(20, 24), (27, 24), (25, 37), (20, 37)])
    pygame.draw.polygon(s, (82, 57, 32), [(29, 24), (35, 26), (33, 34), (28, 31)])
    pygame.draw.rect(s, (92, 98, 108), (13, 12, 3, 4))
    return s

def _weapon_shotgun():
    s = pygame.Surface((40, 40), pygame.SRCALPHA)
    pygame.draw.polygon(s, (78, 50, 26), [(1, 20), (12, 18), (12, 30), (2, 32)])
    pygame.draw.rect(s, (96, 64, 32), (11, 17, 10, 9))
    pygame.draw.rect(s, (52, 56, 64), (20, 16, 18, 4))
    pygame.draw.rect(s, (38, 41, 47), (20, 20, 18, 3))
    pygame.draw.rect(s, (112, 78, 40), (22, 23, 10, 6))
    pygame.draw.rect(s, (128, 88, 46), (23, 24, 8, 2))
    return s

ITEM_IMGS = {
    'medkit': _medkit(), 'ammo': _ammo(), 'treasure': _treasure(),
    'goldkey': _gold_key(), 'silverkey': _silver_key(),
    'smg': _weapon_smg(), 'shotgun': _weapon_shotgun(),
}
ITEM_MAP = {
    'P': 'medkit', 'A': 'ammo', 'T': 'treasure',
    'K': 'goldkey', 'L': 'silverkey', 'S': 'smg', 'Q': 'shotgun',
}
KEY_GOLD_IMG = ITEM_IMGS['goldkey']
KEY_SILVER_IMG = ITEM_IMGS['silverkey']

# ============================ 天空/地面 ============================
def _grad(top, bottom, height):
    strip = pygame.Surface((1, height))
    for y in range(height):
        t = y / max(1, height - 1)
        strip.set_at((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return pygame.transform.scale(strip, (W, height))
