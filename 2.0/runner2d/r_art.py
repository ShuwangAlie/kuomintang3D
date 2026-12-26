"""2.0 横板跑酷模式 —— 程序化美术：光头军人、日军小人、BOSS 汪警卫、墓碑、炸药与场景素材。"""
import pygame, random, math
from r_settings import ZOMBIE_STATS, EXPLOSIVES

_cache = {}


def _surf(w, h, key, fn):
    if key not in _cache:
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        fn(s)
        _cache[key] = s
    return _cache[key]


def _grad(vsurf, top, bottom):
    w, h = vsurf.get_size()
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        pygame.draw.line(vsurf, c + (255,), (0, y), (w, y))


# ============================ 光头军人（玩家） ============================
def soldier_frame(pose='idle', frame=0):
    """光头军人：光头 + 老式军装 + 手臂摆动 / 投掷动作。"""
    return _surf(48, 64, ('soldier', pose, frame), lambda s: _draw_soldier(s, pose, frame))


def _draw_soldier(s, pose, frame):
    skin = (226, 186, 152)
    uniform = (78, 96, 62)
    uniform_d = (52, 66, 42)
    pants = (62, 68, 52)
    boot = (36, 32, 28)

    # 腿
    if pose == 'run':
        swing = int(round(9 * math.sin(frame / 4.0 * math.tau)))
        pygame.draw.rect(s, pants, (17, 40, 6, 16))
        pygame.draw.rect(s, pants, (25, 40, 6, 16))
        pygame.draw.rect(s, boot, (15 + swing, 54, 9, 7))
        pygame.draw.rect(s, boot, (24 - swing, 54, 9, 7))
    elif pose == 'jump':
        pygame.draw.rect(s, pants, (16, 40, 6, 14))
        pygame.draw.rect(s, pants, (26, 38, 6, 15))
        pygame.draw.rect(s, boot, (14, 53, 9, 7))
        pygame.draw.rect(s, boot, (25, 52, 9, 7))
    else:
        pygame.draw.rect(s, pants, (17, 40, 6, 16))
        pygame.draw.rect(s, pants, (25, 40, 6, 16))
        pygame.draw.rect(s, boot, (15, 54, 9, 7))
        pygame.draw.rect(s, boot, (24, 54, 9, 7))

    # 躯干 + 军装领口 + 腰带
    pygame.draw.rect(s, uniform, (14, 24, 20, 18), border_radius=3)
    pygame.draw.rect(s, uniform_d, (14, 24, 20, 4))
    pygame.draw.rect(s, (42, 38, 30), (14, 38, 20, 3))
    pygame.draw.rect(s, (198, 168, 96), (22, 37, 4, 4))  # 铜扣
    pygame.draw.line(s, (105, 124, 84), (24, 26), (24, 37), 1)

    # 头（光头）+ 五官
    pygame.draw.ellipse(s, skin, (15, 5, 18, 19))
    pygame.draw.arc(s, (176, 134, 106), (16, 6, 16, 12), math.pi, math.tau, 1)
    pygame.draw.rect(s, (58, 46, 38), (27, 12, 4, 2))     # 浓眉
    pygame.draw.rect(s, (40, 34, 30), (28, 14, 2, 2))     # 眼
    pygame.draw.line(s, (150, 104, 86), (27, 19), (32, 19), 1)
    pygame.draw.arc(s, (150, 104, 86), (22, 9, 7, 7), 0.1, 1.4, 1)  # 耳

    # 手臂
    if pose == 'throw':
        pygame.draw.line(s, uniform, (18, 27), (8, 13), 6)
        pygame.draw.ellipse(s, skin, (5, 9, 7, 7))
        pygame.draw.line(s, uniform, (32, 27), (36, 39), 6)
        pygame.draw.ellipse(s, skin, (33, 38, 6, 6))
    elif pose == 'run':
        sw = int(round(8 * math.sin(frame / 4.0 * math.tau)))
        pygame.draw.line(s, uniform, (18, 27), (13 + sw, 38), 6)
        pygame.draw.line(s, uniform, (30, 27), (35 - sw, 38), 6)
        pygame.draw.ellipse(s, skin, (11 + sw, 37, 6, 6))
        pygame.draw.ellipse(s, skin, (33 - sw, 37, 6, 6))
    elif pose == 'jump':
        pygame.draw.line(s, uniform, (18, 27), (8, 19), 6)
        pygame.draw.line(s, uniform, (30, 27), (40, 18), 6)
        pygame.draw.ellipse(s, skin, (5, 16, 6, 6))
        pygame.draw.ellipse(s, skin, (38, 15, 6, 6))
    else:
        pygame.draw.line(s, uniform, (18, 27), (14, 39), 6)
        pygame.draw.line(s, uniform, (30, 27), (34, 39), 6)
        pygame.draw.ellipse(s, skin, (11, 38, 6, 6))
        pygame.draw.ellipse(s, skin, (31, 38, 6, 6))


# ============================ 日军小人（9 个兵种，军绿色作战帽 + 土黄军装） ============================
_JP_LOOK = {
    'grunt':     dict(skin=(224, 190, 154), cloth=(164, 146, 102), sx=1.00, sy=1.00, cap=(78, 100, 64)),
    'runner':    dict(skin=(228, 194, 158), cloth=(152, 132, 92),  sx=0.92, sy=0.92, cap=(84, 106, 68)),
    'heavy':     dict(skin=(214, 180, 146), cloth=(140, 128, 96),  sx=1.16, sy=1.04, cap=(68, 90, 58)),
    'crawler':   dict(skin=(220, 186, 150), cloth=(158, 140, 98),  sx=0.96, sy=0.70, cap=(80, 102, 66)),
    'thrower':   dict(skin=(222, 188, 152), cloth=(156, 138, 96),  sx=0.98, sy=1.00, cap=(74, 96, 62)),
    'shielder':  dict(skin=(216, 182, 148), cloth=(146, 134, 98),  sx=1.10, sy=1.04, cap=(70, 92, 60)),
    'bomber':    dict(skin=(226, 192, 156), cloth=(160, 136, 96),  sx=0.98, sy=0.96, cap=(82, 104, 66)),
    'brute':     dict(skin=(208, 174, 140), cloth=(132, 122, 92),  sx=1.36, sy=1.06, cap=(64, 86, 56)),
    'commander': dict(skin=(224, 190, 156), cloth=(148, 132, 92),  sx=1.02, sy=1.03, cap=(72, 96, 60)),
}


def zombie_frame(kind='grunt', frame=0):
    """兼容旧调用名，返回日军小人贴图。"""
    return _surf(56, 76, ('jp_soldier', kind, frame),
                 lambda s: _draw_jp_soldier(s, kind, frame))


def _draw_jp_soldier(s, kind, frame):
    """正面朝向玩家（朝左）的日军小人：帽 → 头 → 躯干 → 腿 → 靴，上下严丝合缝。"""
    look = _JP_LOOK.get(kind, _JP_LOOK['grunt'])
    skin, cloth, cap = look['skin'], look['cloth'], look['cap']
    sx, sy = look['sx'], look['sy']
    cx, by = 28, 70
    sw = 7 if frame % 2 == 0 else -7
    crawl = (kind == 'crawler')
    cloth_d = (max(0, cloth[0] - 44), max(0, cloth[1] - 40), max(0, cloth[2] - 30))
    dx, dy = (-5, 14) if crawl else (0, 0)

    def P(x, y):
        # 统一以脚底 y=70 为锚点，避免头与帽子错位
        return (int(cx + (x - 28) * sx), int(by + (y - 70) * sy))

    def R(x, y, w, h, c, rad=0):
        pygame.draw.rect(s, c, P(x, y) + (max(1, int(w * sx)), max(1, int(h * sy))),
                         border_radius=rad)

    def E(x, y, w, h, c):
        pygame.draw.ellipse(s, c, P(x, y) + (max(1, int(w * sx)), max(1, int(h * sy))))

    def L(p1, p2, c, width=2):
        pygame.draw.line(s, c, P(*p1), P(*p2), max(1, int(width * min(sx, sy))))

    # 腿 + 白布绑腿 + 军靴（匍匐兵腿蜷缩在后）
    if crawl:
        R(28, 53, 8, 11, cloth)
        R(36, 53, 8, 11, cloth)
        R(20 + sw * 0.3, 63, 10, 6, (54, 44, 36))
        R(32 - sw * 0.3, 63, 10, 6, (54, 44, 36))
    else:
        R(16, 44, 7, 20, cloth)
        R(25, 44, 7, 20, cloth)
        R(16, 53, 7, 8, (206, 194, 160))   # 白布绑腿
        R(25, 53, 7, 8, (206, 194, 160))
        R(14 + sw * 0.5, 64, 10, 6, (54, 44, 36))
        R(24 - sw * 0.5, 64, 10, 6, (54, 44, 36))

    # 躯干（军装 + 领口 + 武装带 + 铜扣 + 斜挎子弹带）
    tx, ty = 13 + dx, 25 + dy
    tw, th = 22, (17 if crawl else 21)
    R(tx, ty, tw, th, cloth, 2)
    R(tx, ty, tw, 4, cloth_d)
    R(tx, ty + th - 6, tw, 3, (88, 72, 48))
    R(tx + 9, ty + th - 8, 4, 4, (198, 168, 92))
    L((tx + 3, ty + 2), (tx + tw - 3, ty + th - 2), (112, 88, 56), 2)
    if not crawl:
        R(15, 43, 18, 3, (44, 38, 30))

    # 双臂（朝左，面向玩家）+ 红袖章
    arm_y = ty + 6
    hand_y = arm_y + (2 if frame else -2)
    L((tx + 5, arm_y), (4 + dx, hand_y), cloth, 6)
    E(1 + dx, hand_y - 3, 7, 7, skin)
    L((tx + 18, arm_y), (tx + 10, arm_y + 9), cloth, 5)
    R(tx + 13, arm_y - 1, 5, 4, (186, 46, 40))

    # 头（在躯干正上方，朝左的双眼、浓眉、军须，右耳）
    head_cx, head_cy = 24 + dx, 19 + dy
    E(head_cx - 9, head_cy - 9, 18, 19, skin)
    R(head_cx - 8, head_cy - 2, 4, 2, (52, 40, 30))
    R(head_cx - 1, head_cy - 2, 4, 2, (52, 40, 30))
    R(head_cx - 7, head_cy + 4, 9, 2, (66, 50, 38))
    E(head_cx + 7, head_cy - 2, 4, 5, (188, 150, 120))

    # 兵种专属装备（武器与防具差异化）
    if kind == 'heavy':
        R(tx - 2, ty - 2, tw + 4, 8, (92, 100, 102), 2)     # 钢制护肩
        R(tx + tw, ty + 2, 10, 14, (112, 100, 74), 1)       # 弹药箱
        L((6 + dx, hand_y + 2), (-1 + dx, hand_y - 4), (54, 54, 56), 5)  # 机枪枪管
    elif kind == 'runner':
        L((tx + 4, ty + th - 5), (tx + 18, ty + th - 5), (186, 46, 40), 2)
        L((5 + dx, hand_y + 1), (2 + dx, hand_y - 8), (128, 132, 134), 2)  # 刺刀
    elif kind == 'thrower':
        L((tx + 2, ty + 1), (tx + tw - 3, ty + th - 2), (118, 92, 58), 3)
        hx, hy = P(4 + dx, hand_y)
        pygame.draw.circle(s, (72, 78, 74), (hx, hy - int(5 * sy)), max(2, int(4 * sx)))
        pygame.draw.circle(s, (220, 176, 76), (hx - 1, hy - int(6 * sy)), 1)
    elif kind == 'shielder':
        # 朝左的厚重钢盾：钢板 + 铆钉 + 中央加强筋
        R(4 + dx, ty - 3, 11, th + 10, (104, 112, 116), 2)
        R(5 + dx, ty - 2, 9, th + 8, (138, 146, 148), 1)
        L((6 + dx, ty + th * 0.5), (13 + dx, ty + th * 0.5), (62, 68, 72), 2)
        for ry in (ty + 3, ty + 9, ty + th - 4, ty + th + 2):
            pygame.draw.circle(s, (58, 62, 66), P(7 + dx, ry), max(1, int(1.2 * sx)))
    elif kind == 'bomber':
        # 胸前绑着的炸药包与引信火花
        R(tx + 4, ty + 5, 14, 13, (196, 158, 92), 1)
        R(tx + 7, ty + 8, 8, 7, (190, 48, 42))
        L((tx + 11, ty + 5), (tx + 17, ty - 1), (92, 72, 54), 1)
        fx, fy = P(tx + 17, ty - 1)
        pygame.draw.circle(s, (255, int(160 + 80 * (frame % 2)), 60), (fx, fy), 2)
    elif kind == 'brute':
        R(tx - 4, ty - 6, tw + 8, 10, (88, 94, 98), 2)  # 宽肩钢板
        L((tx + 4, arm_y), (tx + 2, arm_y - 20), (96, 74, 54), 4)
        R(tx - 2, arm_y - 28, 12, 10, (112, 118, 122), 1)
        R(tx - 1, arm_y - 27, 10, 3, (154, 160, 162))
    elif kind == 'commander':
        R(tx - 1, ty + 1, 6, 4, (186, 46, 40))          # 红袖章
        L((tx + tw + 2, ty + 2), (tx + tw + 10, ty + 19), (176, 180, 182), 2)  # 指挥刀
        L((tx, ty - 2), (tx + tw, ty - 2), (202, 168, 86), 2)                  # 肩章
        R(head_cx - 7, head_cy + 4, 14, 3, (56, 42, 32))                       # 军须
    else:
        # 步兵：三八式步枪 + 刺刀
        L((tx + 3, hand_y + 3), (2 + dx, hand_y - 2), (92, 68, 44), 3)
        L((2 + dx, hand_y - 2), (-2 + dx, hand_y - 4), (168, 172, 174), 2)

    # 军绿色作战帽（帽顶 + 帽墙 + 朝左帽檐 + 红帽徽；军官加红缨）
    cap_dark, cap_light = (40, 62, 40), (110, 134, 88)
    cap_cx, cap_y = head_cx, head_cy - 14
    E(cap_cx - 10, cap_y, 20, 10, cap)
    R(cap_cx - 10, cap_y + 5, 20, 5, cap)
    L((cap_cx - 8, cap_y + 5), (cap_cx + 8, cap_y + 5), cap_light, 1)
    pygame.draw.polygon(s, cap_dark, [
        P(cap_cx - 9, cap_y + 8), P(cap_cx - 19, cap_y + 10),
        P(cap_cx - 17, cap_y + 13), P(cap_cx - 8, cap_y + 11),
    ])
    pygame.draw.circle(s, (196, 48, 42),
                       P(cap_cx - 3, cap_y + 7.5),
                       max(1, int(2 * min(sx, sy))))
    if kind == 'commander':
        pygame.draw.line(s, (196, 48, 42), P(cap_cx, cap_y + 2),
                         P(cap_cx, cap_y - 5), max(2, int(2 * sx)))
        pygame.draw.circle(s, (220, 60, 48), P(cap_cx, cap_y - 5), 2)


# ============================ BOSS：汪警卫（发射激光眼的小狗） ============================
def boss_frame(frame=0, charge=0.0, dead=False):
    """汪警卫：土黄色小狗 + 红色警卫项圈 + 军绿小帽 + 蓄能发红光的激光眼。"""
    return _surf(96, 84, ('boss_wang', frame % 4, round(charge, 1), dead),
                 lambda s: _draw_boss_dog(s, frame % 4, charge, dead))


def _draw_boss_dog(s, frame, charge, dead):
    fur = (214, 168, 104)
    fur_hi = (236, 198, 138)
    fur_dark = (156, 112, 64)
    cream = (240, 220, 182)
    boot = (54, 42, 34)
    step = (-5, 5, 4, -4)[frame]
    wag = (-10, -2, 8, 2)[frame]

    # 尾巴（摇摆）
    pygame.draw.line(s, fur_dark, (74, 42), (86, 30 + wag), 7)
    pygame.draw.circle(s, fur_hi, (87, 29 + wag), 4)

    # 四条短腿
    for lx, off in ((34 + step, 0), (48 - step, 0), (62 + step, 0), (72 - step, 0)):
        pygame.draw.rect(s, fur, (lx, 55, 9, 17), border_radius=3)
        pygame.draw.rect(s, boot, (lx - 1, 68, 11, 6), border_radius=2)

    # 身体 + 奶油色肚皮
    pygame.draw.ellipse(s, fur, (26, 32, 56, 32))
    pygame.draw.ellipse(s, fur_hi, (32, 34, 44, 16))
    pygame.draw.ellipse(s, cream, (36, 50, 38, 12))
    # 背部小鞍袋（警卫装备）
    pygame.draw.rect(s, (96, 110, 74), (48, 28, 20, 12), border_radius=2)
    pygame.draw.line(s, (66, 78, 50), (50, 28), (66, 28), 2)

    # 头（朝左）
    pygame.draw.ellipse(s, fur, (12, 18, 40, 36))
    pygame.draw.ellipse(s, cream, (5, 34, 26, 17))
    pygame.draw.ellipse(s, (38, 30, 28), (4, 36, 10, 8))  # 黑鼻头
    pygame.draw.line(s, (92, 62, 46), (10, 47), (24, 47), 2)
    if charge > 0.15 or dead:
        pygame.draw.polygon(s, (218, 72, 72), [(14, 47), (20, 47), (17, 55)])
    # 垂耳（随奔跑摆动）
    pygame.draw.ellipse(s, fur_dark, (24, 12 + step * 0.3, 12, 25))
    pygame.draw.ellipse(s, fur_dark, (42, 12 - step * 0.3, 12, 25))

    # 警卫红项圈 + 金牌
    pygame.draw.rect(s, (186, 44, 38), (29, 42, 9, 20), border_radius=2)
    pygame.draw.circle(s, (236, 198, 96), (33, 54), 5)
    pygame.draw.circle(s, (152, 112, 44), (33, 54), 3)

    # 军绿色小警卫帽 + 红帽徽
    pygame.draw.ellipse(s, (74, 98, 62), (20, 10, 26, 12))
    pygame.draw.rect(s, (74, 98, 62), (20, 16, 26, 5))
    pygame.draw.polygon(s, (42, 62, 40), [(20, 19), (9, 22), (11, 25), (22, 22)])
    pygame.draw.circle(s, (206, 48, 40), (32, 16), 3)

    # 激光眼：平时暗红，蓄力时炽白发光
    eye_col = (255, int(210 - 130 * charge), int(160 - 130 * charge))
    for ex, ey in ((17, 31), (31, 30)):
        if dead:
            pygame.draw.line(s, (50, 30, 28), (ex - 3, ey - 3), (ex + 3, ey + 3), 2)
            pygame.draw.line(s, (50, 30, 28), (ex + 3, ey - 3), (ex - 3, ey + 3), 2)
            continue
        if charge > 0.05:
            glow = pygame.Surface((18, 18), pygame.SRCALPHA)
            r = int(4 + 8 * charge)
            pygame.draw.circle(glow, (255, 60, 40, int(110 * charge)), (9, 9), r)
            s.blit(glow, (ex - 9, ey - 9))
        pygame.draw.ellipse(s, (60, 16, 14), (ex - 4, ey - 3, 9, 7))
        pygame.draw.ellipse(s, eye_col, (ex - 3, ey - 2, 7, 5))
        if charge > 0.35:
            pygame.draw.circle(s, (255, 250, 230), (ex, ey), 2)


# ============================ 日军墓碑 ============================
def tombstone_image(hp_ratio=1.0, style=0):
    key = ('tomb', round(hp_ratio, 1), style)
    return _surf(48, 72, key, lambda s: _draw_tombstone(s, hp_ratio, style))


def _draw_tombstone(s, hp_ratio, style):
    stone = (96, 100, 104) if style != 2 else (78, 88, 98)
    stone_d = (58, 62, 68)
    # 主碑体
    if style == 1:  # 十字墓碑
        pygame.draw.rect(s, stone, (18, 8, 12, 60))
        pygame.draw.rect(s, stone, (8, 20, 32, 11))
        pygame.draw.rect(s, stone_d, (18, 8, 3, 60))
    else:
        pygame.draw.rect(s, stone, (7, 16, 34, 52), border_radius=3)
        pygame.draw.ellipse(s, stone, (7, 4, 34, 28))
        pygame.draw.arc(s, stone_d, (9, 6, 30, 24), math.pi, math.tau, 2)
        pygame.draw.rect(s, stone_d, (7, 62, 34, 5))
    # 刻痕
    if style != 1:
        pygame.draw.line(s, stone_d, (15, 30), (33, 30), 2)
        pygame.draw.line(s, stone_d, (24, 24), (24, 42), 2)
        pygame.draw.line(s, stone_d, (18, 50), (30, 50), 1)
    # 阴森符文（血量越低越红）
    glow = (220, 70, 60) if hp_ratio < 0.5 else (160, 60, 70)
    pygame.draw.circle(s, glow, (24, 56), 3)
    # 裂纹随损伤增加
    cracks = 0 if hp_ratio > 0.75 else 1 if hp_ratio > 0.4 else 3
    if cracks >= 1:
        pygame.draw.lines(s, (36, 36, 40), False,
                          [(12, 24), (20, 34), (16, 44), (26, 52)], 2)
    if cracks >= 3:
        pygame.draw.lines(s, (32, 32, 36), False,
                          [(36, 22), (28, 36), (34, 46), (22, 62)], 2)
        pygame.draw.line(s, (120, 40, 40), (10, 58), (38, 40), 1)


# ============================ 炸药与道具 ============================
def explosive_image(kind, size=24):
    return _surf(size, size, ('exp', kind, size),
                 lambda s: _draw_explosive(s, kind, size))


def _draw_pack(s, x, y, w, h, cloth=(196, 158, 92), rope=(124, 94, 54),
               label=(178, 46, 40), c=1.0, fuse=True, fuse_len=5.0):
    """一包中国老式炸药：粗布包裹 + 麻绳十字捆扎 + 红纸标签 + 导火索。"""
    x, y, w, h = x * c, y * c, w * c, h * c
    # 布包主体与明暗
    pygame.draw.rect(s, cloth, (x, y, w, h), border_radius=max(1, int(2 * c)))
    pygame.draw.rect(s, (min(255, cloth[0] + 24), min(255, cloth[1] + 20),
                         min(255, cloth[2] + 14)),
                     (x + 1 * c, y + 1 * c, w - 2 * c, 2 * c))
    pygame.draw.rect(s, (max(0, cloth[0] - 44), max(0, cloth[1] - 38),
                         max(0, cloth[2] - 26)),
                     (x + 1 * c, y + h - 3 * c, w - 2 * c, 2 * c))
    # 粗布缝线
    for sx in range(int(x + 3 * c), int(x + w - 2 * c), max(2, int(4 * c))):
        pygame.draw.line(s, (128, 100, 62), (sx, y + 1.5 * c), (sx, y + 3 * c), 1)
    # 红纸标签（老式炸药包正面标记）
    lw, lh = w * 0.42, h * 0.46
    lx, ly = x + (w - lw) * 0.5, y + (h - lh) * 0.5
    pygame.draw.rect(s, label, (lx, ly, lw, lh))
    # 标签上的两道浅色横纹，模拟"炸药"字样
    pygame.draw.line(s, (242, 228, 196), (lx + 2 * c, ly + lh * 0.32),
                     (lx + lw - 2 * c, ly + lh * 0.32), max(1, int(c)))
    pygame.draw.line(s, (242, 228, 196), (lx + 2 * c, ly + lh * 0.68),
                     (lx + lw - 2 * c, ly + lh * 0.68), max(1, int(c)))
    # 麻绳十字捆扎
    rw = max(1, int(1.6 * c))
    pygame.draw.line(s, rope, (x + w * 0.5, y), (x + w * 0.5, y + h), rw)
    pygame.draw.line(s, rope, (x, y + h * 0.5), (x + w, y + h * 0.5), rw)
    # 麻绳结
    pygame.draw.circle(s, (146, 112, 68), (int(x + w * 0.5), int(y + h * 0.5)),
                       max(1, int(1.8 * c)))
    # 导火索与雷管
    if fuse:
        fx, fy = x + w * 0.62, y
        pygame.draw.rect(s, (72, 62, 48), (fx - 1.2 * c, fy - 2 * c, 2.4 * c, 2.5 * c))
        pygame.draw.line(s, (88, 72, 54), (fx, fy - 2 * c),
                         (fx + fuse_len * c, fy - fuse_len * c), max(1, int(1.2 * c)))
        pygame.draw.circle(s, (255, 205, 90),
                           (int(fx + fuse_len * c), int(fy - fuse_len * c)),
                           max(1, int(1.4 * c)))


def _draw_explosive(s, kind, size):
    c = size / 24.0
    if kind == 'tnt':
        _draw_pack(s, 3, 8, 18, 13, (198, 160, 92), c=c, fuse_len=5.0)
    elif kind == 'grenade':
        _draw_pack(s, 5, 10, 14, 10, (178, 142, 84), (146, 58, 48),
                   c=c, fuse_len=3.2)
    elif kind == 'molotov':
        _draw_pack(s, 4, 9, 16, 12, (206, 152, 84), (118, 76, 48),
                   (196, 70, 36), c=c, fuse_len=4.0)
        # 浸油布与火苗
        pygame.draw.ellipse(s, (232, 128, 48, 180), (5 * c, 15 * c, 6 * c, 4 * c))
        pygame.draw.polygon(s, (255, 210, 80), [
            (18.5 * c, 8 * c), (20.5 * c, 4.5 * c),
            (21.5 * c, 8 * c), (20 * c, 9.5 * c)])
    else:  # cluster：三包捆扎的集束炸药包
        for bx, by in ((2, 11), (9, 8), (13, 12)):
            _draw_pack(s, bx, by, 9, 8, (168, 130, 86), (120, 88, 54),
                       (172, 48, 42), c=c, fuse=False)
        pygame.draw.line(s, (132, 56, 46), (2 * c, 14.5 * c),
                         (22 * c, 14.5 * c), max(1, int(2 * c)))
        pygame.draw.line(s, (88, 72, 54), (13 * c, 8 * c),
                         (18 * c, 3 * c), max(1, int(1.2 * c)))
        pygame.draw.circle(s, (255, 205, 90), (int(18 * c), int(3 * c)),
                           max(1, int(1.4 * c)))


def pickup_image(kind):
    return _surf(28, 28, ('pickup', kind), lambda s: _draw_pickup(s, kind))


def _draw_pickup(s, kind):
    if kind == 'medkit':
        pygame.draw.rect(s, (236, 232, 224), (3, 6, 22, 18), border_radius=2)
        pygame.draw.rect(s, (210, 60, 54), (12, 9, 4, 12))
        pygame.draw.rect(s, (210, 60, 54), (8, 13, 12, 4))
    else:
        pygame.draw.rect(s, (64, 58, 48), (2, 4, 24, 21), border_radius=2)
        pygame.draw.rect(s, (188, 158, 88), (2, 4, 24, 4))
        img = explosive_image(kind, 18)
        s.blit(img, (5, 7))


# ============================ 场景素材 ============================
def tile_ground(theme, w=64, h=64):
    return _surf(w, h, ('ground', theme['name']),
                 lambda s: _draw_ground(s, theme, w, h))


def _draw_ground(s, theme, w, h):
    base = theme['ground']
    _grad(s, base[0], base[1])
    edge = theme['ground_edge']
    pygame.draw.rect(s, edge, (0, 0, w, 6))
    for y in (18, 40):
        off = 0 if y == 18 else 28
        for x in range(off, w, 32):
            pygame.draw.rect(s, (0, 0, 0, 35), (x, y, 28, 18), 1)


def dead_tree(theme, scale=1.0):
    key = ('tree', theme['name'], scale)
    return _surf(int(90 * scale), int(150 * scale), key,
                 lambda s: _draw_tree(s, theme, scale))


def _draw_tree(s, theme, scale):
    c = theme['silhouette']
    w, h = s.get_size()
    pygame.draw.line(s, c, (w * 0.5, h), (w * 0.48, h * 0.35), int(9 * scale))
    for side, yy, ln in [(-1, 0.62, 0.32), (1, 0.52, 0.36), (-1, 0.40, 0.25), (1, 0.36, 0.22)]:
        x0 = w * 0.49
        y0 = h * yy
        pygame.draw.line(s, c, (x0, y0), (x0 + side * w * ln, y0 - h * 0.18),
                         int(4 * scale))


def graveyard_decor(theme, w=360, h=140):
    """墓园远景剪影：铁栅栏、十字架、错落墓碑，循环平铺做视差。"""
    key = ('graveyard', theme['name'], w, h)
    return _surf(w, h, key, lambda s: _draw_graveyard(s, theme, w, h))


def _draw_graveyard(s, theme, w, h):
    rng = random.Random(theme['name'] + '_grave')
    c = theme['near']
    c2 = theme['silhouette']
    # 铁栅栏（尖头立柱 + 横档）
    for x in range(4, w, 18):
        pygame.draw.line(s, c, (x, 26), (x, h), 2)
        pygame.draw.polygon(s, c, [(x - 3, 26), (x, 16), (x + 3, 26)])
    pygame.draw.line(s, c, (0, 38), (w, 38), 2)
    pygame.draw.line(s, c, (0, h - 12), (w, h - 12), 2)
    # 错落的墓碑与十字架剪影
    for x in range(16, w, 62):
        jx = x + rng.randint(-8, 8)
        if rng.random() < 0.42:
            pygame.draw.rect(s, c2, (jx, 58, 7, 66))
            pygame.draw.rect(s, c2, (jx - 10, 70, 27, 7))
        else:
            bh = rng.randint(34, 54)
            pygame.draw.rect(s, c2, (jx, h - bh, 26, bh), border_radius=2)
            pygame.draw.ellipse(s, c2, (jx, h - bh - 10, 26, 20))
    # 低矮雾气
    fog = pygame.Surface((w, 26), pygame.SRCALPHA)
    for y in range(26):
        fog.fill((*theme['sky_bottom'], int(42 * (1 - y / 26))), (0, y, w, 1))
    s.blit(fog, (0, h - 26))
