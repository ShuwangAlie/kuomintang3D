"""2.0 横板跑酷模式 —— 视差背景、实体绘制、DOOM 风格状态栏与覆盖层。"""
import os, sys, math, random
import pygame
from r_settings import (
    WIN_W, WIN_H, FONT_XS, FONT_S, FONT_M, FONT_L, FONT_XL,
    EXPLOSIVES, EXPLOSIVE_ORDER, ZOMBIE_STATS, BOSS_NAME, BOSS_STATS,
    CHARGE_TIME, MOVE_SPEED, GRAVITY, THROW_VY, CHARGE_MIN, CHARGE_MAX,
)
from r_levels import LEVELS, THEMES
from r_art import (
    soldier_frame, zombie_frame, boss_frame, tombstone_image, explosive_image,
    pickup_image, tile_ground, dead_tree, graveyard_decor, _grad,
)
from r_world import gs
from r_console import console as _console_ref

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)
import doom_ui as du

_sky_cache = {}


def _clamp01(x):
    return max(0.0, min(1.0, x))


def _ease_out_back(x):
    x = _clamp01(x)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


# ============================ UI 动画状态 ============================
ANIM = {
    't': 0.0, 'level': -1,
    'hp': 100.0, 'hp_trail': 100.0, 'score': 0.0,
    'weapon': None, 'weapon_t': 0.0,
    'tomb_ratio': 0.0, 'tomb_flash': 0.0,
    'overlay_key': None, 'overlay_t': 0.0,
}
CONFETTI = []


def _spawn_confetti():
    CONFETTI.clear()
    cols = [(255, 210, 110), (232, 62, 42), (226, 216, 192),
            (200, 156, 76), (176, 30, 24), (244, 200, 96)]
    for _ in range(90):
        CONFETTI.append([
            random.uniform(0, WIN_W), random.uniform(-WIN_H * 0.5, -10),
            random.uniform(-55, 55), random.uniform(70, 185),
            random.randint(4, 9), random.randint(6, 14),
            random.choice(cols), random.uniform(-6, 6), random.uniform(0, math.tau),
        ])


def _update_confetti(dt):
    for c in CONFETTI:
        c[0] += (c[2] + math.sin(ANIM['t'] * 2.5 + c[8]) * 30) * dt
        c[1] += c[3] * dt
        c[8] += c[7] * dt
        if c[1] > WIN_H + 20:
            c[1] = -20
            c[0] = random.uniform(0, WIN_W)


_UNSET = object()


def tick_anim(dt, overlay_key=_UNSET):
    """驱动 UI 动画。overlay_key 由主循环显式传入，解决暂停时动画被重置的问题。"""
    ANIM['t'] += dt
    if ANIM['level'] != gs.level_index:
        ANIM['level'] = gs.level_index
        ANIM['hp'] = ANIM['hp_trail'] = 100.0
        ANIM['score'] = 0.0
        ANIM['tomb_ratio'] = 0.0
        ANIM['tomb_flash'] = 0.0
        ANIM['overlay_key'] = None
        ANIM['overlay_t'] = 0.0
    hp = gs.player.get('hp', 0) if gs.player else 100
    ANIM['hp'] += (hp - ANIM['hp']) * min(1.0, 10.0 * dt)
    ANIM['hp_trail'] += (ANIM['hp'] - ANIM['hp_trail']) * min(1.0, 2.8 * dt)
    ANIM['score'] += (gs.score - ANIM['score']) * min(1.0, 8.0 * dt)
    if ANIM['weapon'] != gs.weapon:
        ANIM['weapon'] = gs.weapon
        ANIM['weapon_t'] = 0.34
    if ANIM['weapon_t'] > 0:
        ANIM['weapon_t'] = max(0.0, ANIM['weapon_t'] - dt)
    ratio = (len(gs.tombs) - sum(1 for q in gs.tombs if q.alive)) / max(1, len(gs.tombs))
    if ratio > ANIM['tomb_ratio'] + 0.001:
        ANIM['tomb_flash'] = 0.7
    ANIM['tomb_ratio'] = ratio
    if ANIM['tomb_flash'] > 0:
        ANIM['tomb_flash'] = max(0.0, ANIM['tomb_flash'] - dt)
    if overlay_key is _UNSET:
        overlay_key = None if gs.state == 'playing' else gs.state
    if overlay_key is None:
        ANIM['overlay_key'] = None
        ANIM['overlay_t'] = 0.0
    else:
        if ANIM['overlay_key'] != overlay_key:
            ANIM['overlay_key'] = overlay_key
            ANIM['overlay_t'] = 0.0
        ANIM['overlay_t'] += dt
        if overlay_key in ('clear', 'win'):
            _update_confetti(dt)


def _sync_anim_if_idle():
    if ANIM['t'] == 0.0 and gs.player:
        ANIM['hp'] = ANIM['hp_trail'] = gs.player.get('hp', 100)
        ANIM['score'] = gs.score
        ANIM['weapon'] = gs.weapon


def _sky(theme):
    key = theme['name']
    if key not in _sky_cache:
        s = pygame.Surface((WIN_W, WIN_H))
        _grad(s, theme['sky_top'], theme['sky_bottom'])
        cx, cy = int(WIN_W * 0.78), 130
        pygame.draw.circle(s, theme['accent'], (cx, cy), 46)
        pygame.draw.circle(s, theme['sky_top'], (cx + 18, cy - 12), 40, 0)
        rng = random.Random(key)
        for _ in range(40):
            x, y = rng.randrange(0, WIN_W), rng.randrange(10, 260)
            pygame.draw.circle(s, (230, 230, 220), (x, y), rng.choice([1, 1, 2]))
        _sky_cache[key] = s
    return _sky_cache[key]


def draw_background(screen):
    th = gs.theme
    screen.blit(_sky(th), (0, 0))
    cam = gs.cam_x

    far_y = 350
    pts = [(0, WIN_H)]
    for x in range(0, WIN_W + 80, 80):
        wx = x + cam * 0.15
        h = 80 + 46 * math.sin(wx * 0.004) + 28 * math.sin(wx * 0.011 + 1.3)
        pts.append((x, int(far_y - h)))
    pts.append((WIN_W, WIN_H))
    pygame.draw.polygon(screen, th['far'], pts)

    mid_off = -(cam * 0.35) % 220
    for i in range(-1, WIN_W // 220 + 2):
        x = int(mid_off + i * 220)
        h = 90 + (i % 3) * 26
        pygame.draw.rect(screen, th['mid'], (x, 470 - h, 130, h + 100))
        pygame.draw.rect(screen, th['mid'], (x + 130, 470 - h + 30, 80, h + 70))
        for wy in range(470 - h + 20, 460, 34):
            pygame.draw.rect(screen, th['near'], (x + 24, wy, 14, 18))
            pygame.draw.rect(screen, th['near'], (x + 70, wy, 14, 18))

    decor = graveyard_decor(th)
    doff = -(cam * 0.48) % 360
    for i in range(-1, WIN_W // 360 + 2):
        screen.blit(decor, (int(doff + i * 360), 380))

    tree = dead_tree(th, 0.9)
    off = -(cam * 0.6) % 360
    for i in range(-1, WIN_W // 360 + 2):
        x = int(off + i * 360)
        screen.blit(tree, (x, 385))
        for gx in range(x + 120, x + 310, 24):
            pygame.draw.line(screen, th['near'], (gx, 430), (gx, 520), 3)
            pygame.draw.line(screen, th['near'], (gx, 430), (gx + 9, 415), 2)


def draw_solids(screen, cam):
    th = gs.theme
    tile = tile_ground(th)
    for (sx, sy, sw, sh) in gs.solids:
        x = int(sx - cam)
        if x + sw < -20 or x > WIN_W + 20:
            continue
        for tx in range(x, x + sw, 64):
            w = min(64, x + sw - tx)
            if w > 0:
                screen.blit(tile, (tx, sy), (0, 0, w, min(64, sh)))
                if sh > 64:
                    for ty in range(sy + 64, sy + sh, 64):
                        hh = min(64, sy + sh - ty)
                        screen.blit(tile, (tx, ty), (0, 0, w, hh))
        pygame.draw.rect(screen, th['ground_edge'], (x, sy, sw, 5))


def draw_tombs(screen, cam):
    for t in gs.tombs:
        x = t.x - cam
        if x < -60 or x > WIN_W + 60:
            continue
        if not t.alive:
            pygame.draw.rect(screen, (72, 70, 72), (x - 20, t.bottom - 14, 40, 14), border_radius=2)
            pygame.draw.rect(screen, (96, 92, 90), (x - 10, t.bottom - 20, 16, 8), border_radius=2)
            continue
        img = tombstone_image(t.hp / t.max_hp, t.style)
        screen.blit(img, (int(x - 24), int(t.bottom - 72)))
        if t.hit_flash > 0:
            s = pygame.Surface((48, 72), pygame.SRCALPHA)
            s.fill((255, 230, 200, int(120 * t.hit_flash / 0.18)))
            screen.blit(s, (int(x - 24), int(t.bottom - 72)))
        if t.hp < t.max_hp:
            pygame.draw.rect(screen, (28, 24, 28), (x - 22, t.bottom - 84, 44, 6))
            pygame.draw.rect(screen, (220, 70, 62),
                             (x - 21, t.bottom - 83, 42 * max(0, t.hp / t.max_hp), 4))


def draw_zombies(screen, cam):
    for z in gs.zombies:
        x = z.x - cam
        if x < -60 or x > WIN_W + 60:
            continue
        frame = int(z.anim_t) % 2
        img = zombie_frame(z.kind, frame)
        if z.kind == 'bomber' and int(gs.t * 12) % 2 == 0:
            glow = img.copy()
            glow.fill((255, 90, 70, 60), None, pygame.BLEND_RGBA_ADD)
            img = glow
        if z.facing > 0:
            img = pygame.transform.flip(img, True, False)
        screen.blit(img, (int(x + z.w * 0.5 - 28), int(z.y + z.h - 70)))
        if getattr(z, 'rally_t', 0) > 0:
            pygame.draw.circle(screen, (235, 185, 80, 120),
                               (int(x + z.w * 0.5), int(z.y + z.h * 0.5)),
                               int(z.w * 0.8), 1)
        if z.hit_flash > 0:
            s = pygame.Surface((z.w, z.h), pygame.SRCALPHA)
            s.fill((255, 255, 255, int(140 * z.hit_flash / 0.18)))
            screen.blit(s, (int(x), int(z.y)))
        if z.hp < z.max_hp:
            pygame.draw.rect(screen, (24, 24, 24), (x, z.y - 9, z.w, 4))
            pygame.draw.rect(screen, (200, 168, 92),
                             (x + 1, z.y - 8, (z.w - 2) * max(0, z.hp / z.max_hp), 2))


def draw_boss(screen, cam):
    """绘制 BOSS「汪警卫」小狗本体、蓄力瞄准线与头顶血条。"""
    b = gs.boss
    if b is None:
        return
    x = b.cx - cam
    if x < -120 or x > WIN_W + 120:
        return
    frame = int(b.anim_t * 7) % 4 if b.phase in ('idle', 'recover') else 0
    img = boss_frame(frame, b.charge_ratio, dead=not b.alive)
    if b.facing > 0:
        img = pygame.transform.flip(img, True, False)
    if b.hit_flash > 0:
        flash = img.copy()
        flash.fill((255, 255, 255, int(150 * b.hit_flash / 0.18)), None, pygame.BLEND_RGBA_ADD)
        img = flash
    draw_x = int(x - 48)
    draw_y = int(b.y + b.h - 84)
    screen.blit(img, (draw_x, draw_y))

    if not b.alive:
        return
    # 蓄力阶段：从双眼向玩家方向画出预瞄红线
    if b.phase == 'charge':
        ex, ey = b.eye_x - cam, b.eye_y
        length = 620 * (0.3 + 0.7 * b.charge_ratio)
        tx = ex + math.cos(b.aim) * length
        ty = ey + math.sin(b.aim) * length
        dash = 14
        col = (255, int(160 - 90 * b.charge_ratio), 70)
        for k in range(0, int(length), dash):
            t0, t1 = k / length, min(1.0, (k + dash * 0.55) / length)
            pygame.draw.line(screen, col,
                             (int(ex + (tx - ex) * t0), int(ey + (ty - ey) * t0)),
                             (int(ex + (tx - ex) * t1), int(ey + (ty - ey) * t1)), 2)
        pygame.draw.circle(screen, (255, 220, 120), (int(ex), int(ey)),
                           int(4 + 5 * b.charge_ratio), 1)

    # 头顶 BOSS 血条
    bw = 86
    bx = int(x - bw * 0.5)
    by = int(b.y - 22)
    pygame.draw.rect(screen, (18, 12, 12), (bx - 2, by - 2, bw + 4, 10))
    pygame.draw.rect(screen, (150, 36, 30), (bx, by, bw * max(0, b.hp / b.max_hp), 6))
    pygame.draw.rect(screen, du.RED_BRIGHT, (bx - 2, by - 2, bw + 4, 10), 1)
    du.bevel_text(screen, FONT_XS, BOSS_NAME, (int(x), by - 18),
                  du.GOLD, center=True)


def draw_boss_laser(screen, cam):
    """激光眼光束：多层红橙白亮线，绘制在玩家之上保证清晰可见。"""
    b = gs.boss
    if b is None or not b.alive or b.phase != 'fire' or not b.laser:
        return
    x1, y1, x2, y2 = b.laser
    x1, x2 = x1 - cam, x2 - cam
    pygame.draw.line(screen, (150, 24, 20), (int(x1), int(y1)), (int(x2), int(y2)), 24)
    pygame.draw.line(screen, (255, 72, 40), (int(x1), int(y1)), (int(x2), int(y2)), 14)
    pygame.draw.line(screen, (255, 178, 70), (int(x1), int(y1)), (int(x2), int(y2)), 8)
    pygame.draw.line(screen, (255, 252, 225), (int(x1), int(y1)), (int(x2), int(y2)), 3)
    pulse = 8 + 4 * math.sin(ANIM['t'] * 40)
    pygame.draw.circle(screen, (255, 90, 50), (int(x1), int(y1)), int(pulse + 5))
    pygame.draw.circle(screen, (255, 250, 220), (int(x1), int(y1)), int(pulse * 0.6))


def draw_player(screen, cam):
    p = gs.player
    x = p['x'] - cam
    frame = int(p['anim_t']) % 4 if p['pose'] == 'run' else 0
    img = soldier_frame(p['pose'], frame)
    if p['invuln'] > 0 and int(p['invuln'] * 18) % 2 == 0:
        s = img.copy()
        s.fill((255, 120, 120, 90), None, pygame.BLEND_RGBA_MULT)
        img = s
    draw_x = int(x + p['w'] * 0.5 - 24)
    draw_y = int(p['y'] + p['h'] - 60)
    if p['facing'] < 0:
        img = pygame.transform.flip(img, True, False)
    if p.get('sprint') and abs(p['vx']) > MOVE_SPEED:
        for off, alpha in ((14, 70), (26, 35)):
            ghost = img.copy()
            ghost.fill((255, 255, 255, alpha), None, pygame.BLEND_RGBA_MULT)
            screen.blit(ghost, (draw_x - p['facing'] * off, draw_y))
    screen.blit(img, (draw_x, draw_y))

    # 蓄力刻度槽与投掷抛物预测轨迹
    if gs.charging:
        t = min(1.0, gs.charge / CHARGE_TIME)
        bx = int(x + p['w'] * 0.5 - 24)
        by = int(p['y'] - 20)
        col = (120, 230, 130) if t < 0.65 else (255, 190, 70) if t < 0.9 else du.RED_BRIGHT
        pygame.draw.rect(screen, (18, 14, 14), (bx, by, 48, 9))
        pygame.draw.rect(screen, col, (bx + 1, by + 1, 46 * t, 7))
        if t > 0.9 and math.sin(ANIM['t'] * 22) > 0:
            pygame.draw.rect(screen, du.GOLD, (bx - 2, by - 2, 52, 13), 1)
        st = EXPLOSIVES[gs.weapon]
        speed = (CHARGE_MIN + (CHARGE_MAX - CHARGE_MIN) * t) * st['speed']
        px = x + p['w'] * 0.5 + p['facing'] * 16
        py = p['y'] + 18
        vx, vy = p['facing'] * speed + p['vx'] * 0.25, THROW_VY * (0.72 + 0.38 * t)
        for k in range(16):
            step = 0.055
            vy = min(900.0, vy + GRAVITY * 0.82 * step)
            px += vx * step
            py += vy * step
            if py > 540:
                break
            r = max(1, 3 - k // 6)
            pygame.draw.circle(screen, col + (max(70, 220 - k * 10),),
                               (int(px), int(py)), r)


def draw_explosives(screen, cam):
    for e in gs.explosives:
        x, y = e.x - cam, e.y
        if x < -30 or x > WIN_W + 30:
            continue
        img = explosive_image(e.kind if not e.is_child else 'grenade', 22 if not e.is_child else 16)
        if abs(e.spin) > 0.1:
            img = pygame.transform.rotate(img, math.degrees(e.spin) % 360)
        screen.blit(img, (int(x - img.get_width() // 2), int(y - img.get_height() // 2)))
        if random.random() < 0.6:
            pygame.draw.circle(screen, (255, 220, 90),
                               (int(x + 6), int(y - 8)), random.choice([2, 3]))

    for f in gs.fires:
        x, y = f.x - cam, f.y
        r = f.radius * (0.75 + 0.15 * math.sin(gs.t * 14)) * min(1.0, f.life / 0.6)
        s = pygame.Surface((int(r * 2), int(r)), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (255, 120, 40, 100), (0, r * 0.35, r * 2, r * 0.65))
        pygame.draw.ellipse(s, (255, 205, 70, 130), (r * 0.25, r * 0.15, r * 1.5, r * 0.8))
        screen.blit(s, (int(x - r), int(y - r * 0.5)))


def draw_projectiles(screen, cam):
    for pr in gs.projectiles:
        x, y = pr.x - cam, pr.y
        if x < -30 or x > WIN_W + 30:
            continue
        pygame.draw.line(screen, (168, 158, 128, 110),
                         (int(x - pr.vx * 0.025), int(y - pr.vy * 0.025)),
                         (int(x), int(y)), 3)
        pygame.draw.circle(screen, (218, 208, 178), (int(x), int(y)), pr.r)
        pygame.draw.circle(screen, (112, 44, 40), (int(x - 2), int(y - 1)), 2)
        pygame.draw.circle(screen, (255, 110, 80, 140), (int(x + 3), int(y + 2)), 2)


def draw_pickups(screen, cam):
    for pk in gs.pickups:
        x = pk.x - cam
        if x < -30 or x > WIN_W + 30:
            continue
        bob = math.sin(gs.t * 3.5 + pk.bob) * 4
        img = pickup_image(pk.kind)
        pygame.draw.circle(screen, (255, 220, 120, 45), (int(x), int(pk.y + bob + 8)), 16)
        screen.blit(img, (int(x - 14), int(pk.y - 14 + bob)))


def draw_particles(screen, cam):
    for pt in gs.particles:
        a = max(0, min(255, int(255 * pt.life / pt.max_life)))
        pygame.draw.circle(screen, pt.color,
                           (int(pt.x - cam), int(pt.y)), max(1, int(pt.size * a / 255)))
    for (x, y, text, color, life) in gs.texts:
        surf = FONT_S.render(text, True, color)
        surf.set_alpha(int(255 * _clamp01(life / 0.35)))
        screen.blit(surf, (int(x - cam - surf.get_width() * 0.5), int(y)))


# ============================ DOOM 状态栏 ============================
DEBUG_BTN_RECT = pygame.Rect(WIN_W - 220, 3, 120, 24)
ENG_BTN_RECT = pygame.Rect(WIN_W - 94, 3, 78, 24)


def console_active():
    try:
        return bool(_console_ref.active)
    except Exception:
        return False


def draw_hud(screen):
    _sync_anim_if_idle()
    t = ANIM['t']
    p = gs.player
    remain = sum(1 for q in gs.tombs if q.alive)
    total = len(gs.tombs)
    cleared = total - remain

    # 顶部细金属条
    screen.blit(du.metal_surface(WIN_W, 30, 11, dark=True), (0, 0))
    pygame.draw.line(screen, du.RED, (0, 30), (WIN_W, 30), 2)
    du.bevel_text(screen, FONT_S, f"第 {gs.level_index + 1} 关 · {gs.level['name']}",
                  (14, 5), du.BONE)
    tip = 'A/D 移动  Shift 冲刺  W/空格 跳  左键/J 投掷  1-4 换包'
    if DEBUG_BTN_RECT.x - FONT_XS.size(tip)[0] - 16 > 250:
        du.bevel_text(screen, FONT_XS, tip,
                      (DEBUG_BTN_RECT.x - FONT_XS.size(tip)[0] - 14, 8), du.BONE_DIM)
    pulse = 0.5 + 0.5 * math.sin(t * 4.0)
    du.draw_metal_frame(screen, DEBUG_BTN_RECT, active=not console_active(),
                        pulse=pulse, radius=2, rivets=False)
    du.bevel_text(screen, FONT_XS, 'F1  DEBUG',
                  (DEBUG_BTN_RECT.centerx, DEBUG_BTN_RECT.centery), du.GOLD, center=True)
    du.draw_metal_frame(screen, ENG_BTN_RECT, active=False, radius=2, rivets=False)
    du.bevel_text(screen, FONT_XS, 'ENG · F2',
                  (ENG_BTN_RECT.centerx, ENG_BTN_RECT.centery),
                  (150, 220, 150) if du.ENGlish_READY else du.RED_BRIGHT,
                  center=True)

    # BOSS 战：顶部金属 BOSS 血条与状态
    if gs.boss is not None and gs.boss.alive:
        b = gs.boss
        bx, by, bw, bh = (WIN_W - 460) // 2, 64, 460, 32
        screen.blit(du.metal_surface(bw, bh, 23, dark=True), (bx, by))
        pygame.draw.rect(screen, du.RED_BRIGHT, (bx, by, bw, bh), 2)
        du.bevel_text(screen, FONT_XS, f'BOSS · {BOSS_NAME}',
                      (bx + 14, by + 4), du.GOLD)
        phase_txt = {'idle': '追击中', 'charge': '激光眼蓄力！',
                     'fire': '发射激光！', 'recover': '冷却中'}.get(b.phase, '')
        du.bevel_text(screen, FONT_XS, phase_txt,
                      (bx + 14, by + 17),
                      (255, 190, 90) if b.phase in ('charge', 'fire') else du.BONE)
        bar_x, bar_y, bar_w = bx + 170, by + 11, 274
        pygame.draw.rect(screen, (18, 12, 12), (bar_x, bar_y, bar_w, 12))
        ratio = du.clamp01(b.hp / b.max_hp)
        for k in range(14):
            seg_x = bar_x + 2 + k * (bar_w - 4) / 14
            if ratio > k / 14:
                col = (232, 62, 42) if k % 2 == 0 else (198, 42, 32)
                pygame.draw.rect(screen, col, (int(seg_x), bar_y + 2, int((bar_w - 4) / 14) - 2, 8))
        hp_txt = f'{int(b.hp)}/{b.max_hp}'
        du.bevel_text(screen, FONT_XS, hp_txt,
                      (bx + bw - 10 - FONT_XS.size(hp_txt)[0], by + 3), du.BONE)

    # 底部 DOOM 经典状态栏（五栏：AMMO / HEALTH / FACE / ARMS / TOMBS）
    sy = WIN_H - 68
    screen.blit(du.metal_surface(WIN_W, 68, 13), (0, sy))
    pygame.draw.line(screen, du.RED, (0, sy), (WIN_W, sy), 3)
    for sx in (210, 500, 590, 900):
        pygame.draw.line(screen, du.METAL_LO, (sx, sy + 6), (sx, WIN_H - 6), 3)
        pygame.draw.line(screen, du.METAL_HI, (sx + 2, sy + 6), (sx + 2, WIN_H - 6), 1)

    # 1. AMMO
    st = EXPLOSIVES[gs.weapon]
    du.bevel_text(screen, FONT_XS, 'AMMO', (16, sy + 5), du.BONE_DIM)
    du.bevel_text(screen, FONT_L, f"{gs.ammo[gs.weapon]:02d}", (16, sy + 22), du.GOLD,
                  highlight=(255, 235, 160))
    du.bevel_text(screen, FONT_XS, st['short'], (116, sy + 40), du.BONE)

    # 2. HEALTH：10 段刻度血条 + 平滑尾迹
    du.bevel_text(screen, FONT_XS, 'HEALTH', (226, sy + 5), du.BONE_DIM)
    hp_col = du.RED_BRIGHT if p['hp'] > 35 else (255, 90, 60)
    du.bevel_text(screen, FONT_L, f"{int(p['hp']):03d}%", (226, sy + 22), hp_col,
                  highlight=(255, 170, 130) if p['hp'] <= 35 else None)
    bx, by, bw, bh = 350, sy + 30, 136, 26
    pygame.draw.rect(screen, (18, 16, 16), (bx, by, bw, bh))
    trail = du.clamp01(ANIM['hp_trail'] / 100)
    if trail > ANIM['hp'] / 100 + 0.005:
        pygame.draw.rect(screen, du.BRASS, (bx + 2, by + 2, (bw - 4) * trail, bh - 4))
    hp = du.clamp01(ANIM['hp'] / 100)
    for k in range(10):
        sx = bx + 3 + k * 13.2
        lit = hp > k * 0.1
        c = (198, 48, 36) if lit else (40, 30, 30)
        pygame.draw.rect(screen, c, (int(sx), by + 3, 12, bh - 6))
        if lit:
            pygame.draw.line(screen, (255, 180, 120), (int(sx), by + 3),
                             (int(sx) + 12, by + 3), 1)
    if p['hp'] <= 35:
        a = int(80 + 90 * (0.5 + 0.5 * math.sin(t * 8)))
        pygame.draw.rect(screen, (255, 60, 40, a), (bx - 2, by - 2, bw + 4, bh + 4), 2)

    # 3. FACE：光头军人状态脸
    screen.blit(du.doom_face(p['hp'] / 100, hurt=(p['invuln'] > 0.15),
                             dead=(p['hp'] <= 0), facing=p['facing'], t=t),
                (510, sy + 10))
    du.bevel_text(screen, FONT_XS, 'SPRINT' if p.get('sprint') else 'FACE',
                  (534, sy + 51), du.GOLD if p.get('sprint') else du.BONE_DIM,
                  center=True)

    # 4. ARMS：4 个炸药包槽
    du.bevel_text(screen, FONT_XS, 'ARMS', (606, sy + 5), du.BONE_DIM)
    for i, kind in enumerate(EXPLOSIVE_ORDER):
        box = pygame.Rect(606 + i * 72, sy + 26, 66, 34)
        unlocked = kind in gs.unlocked
        active = kind == gs.weapon
        pulse = 0.5 + 0.5 * math.sin(t * 5.0) if active else 0.0
        du.draw_metal_frame(screen, box, active=active, pulse=pulse,
                            radius=2, rivets=False)
        if unlocked:
            screen.blit(explosive_image(kind, 22), (box.x + 3, box.y + 5))
            du.bevel_text(screen, FONT_XS, str(i + 1), (box.x + 50, box.y + 3),
                          du.GOLD if active else du.BONE_DIM)
            du.bevel_text(screen, FONT_XS, f"{gs.ammo[kind]}", (box.x + 32, box.y + 17),
                          du.GOLD if active else du.BONE)
        else:
            du.bevel_text(screen, FONT_XS, '--', (box.x + 24, box.y + 10), (90, 84, 78))

    # 5. TOMBS：墓碑进度 + 得分
    du.bevel_text(screen, FONT_XS, 'TOMBS', (916, sy + 4), du.BONE_DIM)
    cnt = f"{cleared} / {total}"
    du.bevel_text(screen, FONT_S, cnt, (WIN_W - 16 - FONT_S.size(cnt)[0], sy + 3), du.GOLD)
    pygame.draw.rect(screen, (20, 16, 16), (916, sy + 26, 188, 8))
    col = (255, 235, 160) if ANIM['tomb_flash'] > 0.15 else du.RED_BRIGHT
    pygame.draw.rect(screen, col, (917, sy + 27, 186 * ANIM['tomb_ratio'], 6))
    du.bevel_text(screen, FONT_XS, f"SCORE {int(ANIM['score'])}   KILLS {gs.kills}",
                  (916, sy + 44), du.BONE_DIM)

    # 开局操作提示：淡入后自动淡出，避免长期遮挡画面
    intro = 1.0 - du.clamp01((gs.time_played - 5.0) / 1.5)
    if intro > 0.01 and gs.toast_t <= 0:
        a = int(200 * intro * du.clamp01(gs.time_played / 0.5))
        hint = 'A/D 移动  Shift 冲刺  W/空格 二段跳  左键/J 蓄力投掷  1-4 换炸药包  炸毁墓碑后决战 BOSS 汪警卫'
        hw = FONT_XS.size(hint)[0] + 24
        panel = pygame.Surface((hw, 26), pygame.SRCALPHA)
        panel.fill((18, 12, 12, int(190 * intro)))
        pygame.draw.rect(panel, du.RED_BRIGHT + (a,), (0, 0, hw, 26), 1)
        du.bevel_text(panel, FONT_XS, hint, (12, 5), du.BONE, alpha=a)
        screen.blit(panel, ((WIN_W - hw) // 2, sy - 36))

    # DOOM 金属横幅 Toast
    if gs.toast_t > 0:
        fade = min(1.0, gs.toast_t / 0.45)
        slide = int((1.0 - min(1.0, (4.0 - gs.toast_t) / 0.25)) * 18)
        txt = FONT_S.render(gs.toast, True, du.BONE)
        txt.set_alpha(int(255 * fade))
        tw = txt.get_width() + 40
        box = pygame.Rect(WIN_W // 2 - tw // 2, sy - 44 + slide, tw, 36)
        panel = pygame.Surface((tw, 36), pygame.SRCALPHA)
        panel.fill((24, 16, 16, int(225 * fade)))
        pygame.draw.rect(panel, du.RED_BRIGHT + (int(255 * fade),), (0, 0, tw, 36), 2)
        pygame.draw.rect(panel, du.GOLD + (int(230 * fade),), (5, 5, 4, 26))
        screen.blit(panel, box)
        screen.blit(txt, (box.x + 18, box.y + 8))


def draw_tomb_indicators(screen, cam):
    """屏幕外最近墓碑或 BOSS 的方向箭头，避免长墓园里找不到目标。"""
    b = gs.boss
    if b is not None and b.alive:
        sx = b.cx - cam
        if sx < -40 or sx > WIN_W + 40:
            side = sx < 0
            dist = abs(sx - (0 if side else WIN_W))
            ax = 36 if side else WIN_W - 36
            ay = WIN_H // 2 - 40
            pulse = 0.6 + 0.4 * math.sin(ANIM['t'] * 6.0)
            col = (255, int(80 + 60 * pulse), 60)
            pts = ([(ax - 14, ay - 12), (ax + 10, ay), (ax - 14, ay + 12)]
                   if side else
                   [(ax + 14, ay - 12), (ax - 10, ay), (ax + 14, ay + 12)])
            pygame.draw.polygon(screen, col, pts)
            du.bevel_text(screen, FONT_XS, f'BOSS {BOSS_NAME} {int(dist)}m',
                          (ax, ay + 22), du.GOLD, center=True)
        du.bevel_text(screen, FONT_S, f'BOSS「{BOSS_NAME}」出现！用炸药包击败它',
                      (WIN_W // 2, 106), du.RED_BRIGHT, center=True)
        return

    left = right = None
    ld = rd = 1e9
    for t in gs.tombs:
        if not t.alive:
            continue
        sx = t.cx - cam
        if sx < 0 and -sx < ld:
            left, ld = sx, -sx
        elif sx > WIN_W and sx - WIN_W < rd:
            right, rd = sx, sx - WIN_W
    remain = sum(1 for q in gs.tombs if q.alive)
    for side, dist in ((left, ld), (right, rd)):
        if side is None:
            continue
        ax = 36 if side is left else WIN_W - 36
        ay = WIN_H // 2 - 40
        pulse = 0.6 + 0.4 * math.sin(ANIM['t'] * 6.0)
        col = (255, int(80 + 60 * pulse), 60)
        pts = ([(ax - 14, ay - 12), (ax + 10, ay), (ax - 14, ay + 12)]
               if side is left else
               [(ax + 14, ay - 12), (ax - 10, ay), (ax + 14, ay + 12)])
        pygame.draw.polygon(screen, col, pts)
        du.bevel_text(screen, FONT_XS, f'墓碑 {int(dist)}m',
                      (ax, ay + 22), du.GOLD, center=True)
    if left is not None or right is not None:
        du.bevel_text(screen, FONT_XS, f'剩余 {remain} 座',
                      (WIN_W // 2, 40), du.GOLD, center=True)


def draw_game(screen):
    dx = 0
    if gs.shake_t > 0:
        dx = random.uniform(-gs.shake_pow, gs.shake_pow) * min(1.0, gs.shake_t * 4)
    cam = gs.cam_x - dx
    draw_background(screen)
    draw_solids(screen, cam)
    draw_pickups(screen, cam)
    draw_tombs(screen, cam)
    draw_zombies(screen, cam)
    draw_boss(screen, cam)
    draw_explosives(screen, cam)
    draw_projectiles(screen, cam)
    draw_player(screen, cam)
    draw_boss_laser(screen, cam)
    draw_particles(screen, cam)
    draw_tomb_indicators(screen, cam)
    draw_hud(screen)
    if gs.hurt_flash > 0:
        a = int(110 * min(1.0, gs.hurt_flash / 0.45))
        s = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
        s.fill((220, 40, 40, a))
        screen.blit(s, (0, 0))


# ============================ DOOM 覆盖层 ============================
def _panel(screen, key, title, lines, hint, title_color=None, confetti=False):
    if ANIM['overlay_key'] != key:
        ANIM['overlay_key'] = key
        ANIM['overlay_t'] = 0.0
        if confetti:
            _spawn_confetti()
    ot = ANIM['overlay_t']
    dim = _clamp01((ot + 0.08) / 0.28)
    s = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
    s.fill((12, 6, 6, int(205 * dim)))
    screen.blit(s, (0, 0))

    scale = 0.86 + 0.14 * _ease_out_back(ot / 0.42)
    bw, bh = int(660 * scale), int(380 * scale)
    box = pygame.Rect(WIN_W // 2 - bw // 2, 320 - bh // 2, bw, bh)
    screen.blit(du.metal_surface(bw, bh, 17, dark=True), (box.x, box.y))
    col = title_color or du.RED_BRIGHT
    pygame.draw.rect(screen, col if title_color else du.STONE_LIGHT,
                     box, 3, border_radius=4)
    pygame.draw.rect(screen, du.RED_DARK, box.inflate(-8, -8), 1)

    a_title = int(255 * _clamp01((ot + 0.08) / 0.28))
    t = FONT_L.render(title, True, col)
    t.set_alpha(a_title)
    sh = FONT_L.render(title, True, (10, 6, 6))
    sh.set_alpha(a_title)
    screen.blit(sh, (WIN_W // 2 - t.get_width() // 2 + 4, 172))
    screen.blit(t, (WIN_W // 2 - t.get_width() // 2, 168))
    pygame.draw.line(screen, du.RED, (box.x + 40, 214), (box.right - 40, 214), 2)

    y = 250
    for idx, item in enumerate(lines):
        text, line_col = item if isinstance(item, tuple) else (item, None)
        a = int(255 * _clamp01((ot + 0.06 - 0.06 * idx) / 0.26))
        du.bevel_text(screen, FONT_M, text,
                      (WIN_W // 2, y + int((1 - a / 255) * 10)),
                      line_col or (du.BONE if idx < len(lines) - 1 else du.GOLD),
                      center=True, alpha=a)
        y += 42
    blink = 0.5 + 0.5 * math.sin(ANIM['t'] * 6.0)
    hcol = tuple(int(du.GOLD[j] * (0.6 + 0.4 * blink)) for j in range(3))
    du.bevel_text(screen, FONT_S, hint, (WIN_W // 2, box.bottom - 34),
                  hcol, center=True, alpha=int(255 * _clamp01((ot + 0.08) / 0.3)))

    if confetti:
        for c in CONFETTI:
            cs = pygame.Surface((c[4] + 2, c[5] + 2), pygame.SRCALPHA)
            pygame.draw.rect(cs, c[6] + (235,), (0, 0, c[4], c[5]))
            cs = pygame.transform.rotate(cs, math.degrees(c[8]))
            screen.blit(cs, (int(c[0]), int(c[1])))


# ============================ DOOM 暂停菜单 ============================
PAUSE_ITEMS = [
    ('继续游戏',   'ENTER / P / ESC'),
    ('重试本关',   'R'),
    ('调试控制台', 'F1 / ~'),
    ('返回关卡选择', 'Q'),
]
PAUSE_BTN_RECTS = [pygame.Rect(WIN_W // 2 - 205, 238 + i * 58, 410, 46)
                   for i in range(len(PAUSE_ITEMS))]


def draw_pause_overlay(screen, sel=0):
    """DOOM 风格暂停菜单：金属面板、可选按钮、快捷键与鼠标点击一致。"""
    if ANIM['overlay_key'] != 'pause':
        ANIM['overlay_key'] = 'pause'
        ANIM['overlay_t'] = 0.0
    ot = ANIM['overlay_t']
    dim = _clamp01((ot + 0.08) / 0.25)
    shade = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
    shade.fill((10, 5, 6, int(210 * dim)))
    screen.blit(shade, (0, 0))

    scale = 0.90 + 0.10 * _ease_out_back(ot / 0.38)
    bw, bh = int(620 * scale), int(420 * scale)
    box = pygame.Rect(WIN_W // 2 - bw // 2, 330 - bh // 2, bw, bh)
    screen.blit(du.metal_surface(bw, bh, 19, dark=True), (box.x, box.y))
    pygame.draw.rect(screen, du.STONE_LIGHT, box, 3, border_radius=4)
    pygame.draw.rect(screen, du.RED_DARK, box.inflate(-8, -8), 1)
    du.doom_title(screen, FONT_L, 'PAUSED', WIN_W // 2, 154, ANIM['t'], scale=0.95)
    du.bevel_text(screen, FONT_XS, '游戏已暂停 · ↑/↓ 选择菜单，Enter 确认',
                  (WIN_W // 2, 202), du.BONE_DIM, center=True,
                  alpha=int(255 * _clamp01((ot + 0.08) / 0.25)))

    pulse = 0.5 + 0.5 * math.sin(ANIM['t'] * 5.0)
    for i, (label, key_hint) in enumerate(PAUSE_ITEMS):
        slide = int((1 - _ease_out_back((ot - 0.04 * i) / 0.34)) * 26)
        r = PAUSE_BTN_RECTS[i].move(slide, 0)
        active = (i == sel)
        du.draw_metal_frame(screen, r, active=active, pulse=pulse,
                            radius=3, rivets=False)
        a = int(255 * _clamp01((ot + 0.08 - 0.04 * i) / 0.24))
        du.bevel_text(screen, FONT_M, label, (r.x + 28, r.centery),
                      du.RED_BRIGHT if active else du.BONE,
                      highlight=(255, 160, 120) if active else None,
                      center=False, alpha=a)
        kw = FONT_XS.size(key_hint)[0]
        du.bevel_text(screen, FONT_XS, key_hint,
                      (r.right - 18 - kw, r.centery),
                      du.GOLD if active else du.BONE_DIM, alpha=a)
        if active:
            du.skull_cursor(screen, r.x - 32, r.centery - 9, ANIM['t'])
    blink = 0.5 + 0.5 * math.sin(ANIM['t'] * 6.0)
    hcol = tuple(int(du.GOLD[j] * (0.6 + 0.4 * blink)) for j in range(3))
    du.bevel_text(screen, FONT_XS, '点击按钮或按对应快捷键执行',
                  (WIN_W // 2, box.bottom - 24), hcol, center=True,
                  alpha=int(255 * _clamp01((ot + 0.08) / 0.3)))


def draw_dead_overlay(screen):
    _panel(screen, 'dead', 'YOU DIED', [
        (f"第 {gs.level_index + 1} 关 · {gs.level['name']}", du.BONE),
        (f"得分 {gs.score}   击杀 {gs.kills}", du.BONE),
        ('按 R 重试本关 / ESC 返回关卡选择', du.RED_BRIGHT),
    ], 'PRESS R TO TRY AGAIN', title_color=(255, 70, 50))


def draw_clear_overlay(screen):
    _panel(screen, 'clear', 'LEVEL COMPLETE', [
        (f"墓碑与 BOSS「{BOSS_NAME}」全部消灭！得分 {gs.score}", du.GOLD),
        (f"用时 {int(gs.time_played)} 秒   击杀 {gs.kills}", du.BONE),
        ('按 Enter 进入下一关', du.GOLD),
    ], 'PRESS ENTER FOR NEXT LEVEL', title_color=(244, 200, 96), confetti=True)


def draw_win_overlay(screen):
    _panel(screen, 'win', 'THE END', [
        (f"日军墓碑全毁，BOSS「{BOSS_NAME}」已被击败！", du.GOLD),
        (f"最终得分 {gs.score}   总击杀 {gs.kills}", du.BONE),
        ('按 R 从第一关重新开始', du.GOLD),
    ], 'PRESS R TO PLAY AGAIN', title_color=(244, 200, 96), confetti=True)
