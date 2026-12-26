"""地图几何、玩家/敌人逻辑、关卡加载、全局游戏状态。"""
import pygame, math, random
from settings import (
    PLANE_LEN, W, held_keys, play,
    SND_SHOOT, SND_HURT, SND_PICKUP, SND_DOOR, SND_DIE,
    SND_LOCKED, SND_KEY, SND_ALERT, SND_SUMMON,
    SND_BOSS_SHOOT, SND_BOSS_DIE, SND_LEVEL,
    SND_RELOAD, SND_RELOAD_IN, SND_RELOAD_DONE, SND_EMPTY, SND_SWITCH,
    WEAPONS, WEAPON_ORDER, DEFAULT_WEAPON,
)
from art import WALL_CHARS
from levels import LEVELS

MAP_W = MAP_H = 24
grid = [list(row) for row in LEVELS[0]["map"]]


# ============================ 地图 / 几何工具 ============================
def is_wall(x, y):
    mx, my = int(x), int(y)
    if mx < 0 or my < 0 or mx >= MAP_W or my >= MAP_H:
        return True
    return grid[my][mx] in WALL_CHARS

def can_stand(x, y, r=0.22):
    for cx in (-r, r):
        for cy in (-r, r):
            if is_wall(x + cx, y + cy):
                return False
    return True

def los(x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    steps = max(1, int(dist * 12))
    for i in range(1, steps):
        t = i / steps
        if is_wall(x0 + dx * t, y0 + dy * t):
            return False
    return True

def wall_hit_distance(px, py, dx, dy, maxd=24.0, step=0.07):
    d = 0.0
    while d < maxd:
        d += step
        if is_wall(px + dx * d, py + dy * d):
            return d
    return maxd

def random_open_near(cx, cy, min_r=2.5, max_r=6.0):
    for _ in range(40):
        a = random.uniform(0, math.tau)
        r = random.uniform(min_r, max_r)
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        if can_stand(x, y, 0.30):
            return x, y
    return None

# ============================ 数值 ============================
ENEMY_STATS = {
    'guard': {'hp': 40,  'speed': 1.5, 'dmg': (4, 8),   'score': 100, 'range': 1.0},
    'ss':    {'hp': 70,  'speed': 2.2, 'dmg': (7, 12),  'score': 200, 'range': 1.1},
    'elite': {'hp': 120, 'speed': 1.8, 'dmg': (10, 16), 'score': 400, 'range': 1.0},
    'boss':  {'hp': 620, 'speed': 1.3, 'dmg': (16, 24), 'score': 5000, 'range': 2.2},
}

# ============================ 粒子 / 投射物 ============================
class Particle:
    __slots__ = ('x', 'y', 'z', 'vx', 'vy', 'vz', 'life', 'max_life', 'color', 'size', 'gravity')

    def __init__(self, x, y, vx=0.0, vy=0.0, z=0.4, vz=0.0,
                 life=0.5, color=(180, 30, 30), size=0.045, gravity=2.4):
        self.x, self.y, self.z = x, y, z
        self.vx, self.vy, self.vz = vx, vy, vz
        self.life = self.max_life = life
        self.color = color
        self.size = size
        self.gravity = gravity

    def update(self, dt):
        self.life -= dt
        damp = max(0.0, 1.0 - 2.2 * dt)
        self.vx *= damp
        self.vy *= damp
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.z += self.vz * dt
        self.vz -= self.gravity * dt
        if self.z < 0.02:
            self.z = 0.02
            self.vz = 0.0

class Projectile:
    def __init__(self, x, y, dx, dy, speed=6.0, damage=12):
        self.x, self.y = x, y
        self.dx, self.dy = dx, dy
        self.speed = speed
        self.damage = damage
        self.life = 5.0
        self.alive = True
        self.trail = 0.0

def add_particle(p):
    if len(gs.particles) < 320:
        gs.particles.append(p)

def spawn_blood(x, y, count=10, color=(165, 20, 20), power=2.4):
    for _ in range(count):
        a = random.uniform(0, math.tau)
        sp = random.uniform(0.3, power)
        add_particle(Particle(
            x + random.uniform(-0.12, 0.12), y + random.uniform(-0.12, 0.12),
            vx=math.cos(a) * sp, vy=math.sin(a) * sp,
            z=random.uniform(0.25, 0.65), vz=random.uniform(0.4, 1.6),
            life=random.uniform(0.35, 0.9), color=color,
            size=random.uniform(0.025, 0.06), gravity=3.2))

def spawn_sparks(x, y, count=8, color=(255, 205, 90), power=2.8):
    for _ in range(count):
        a = random.uniform(0, math.tau)
        sp = random.uniform(0.8, power)
        add_particle(Particle(
            x, y, vx=math.cos(a) * sp, vy=math.sin(a) * sp,
            z=random.uniform(0.35, 0.75), vz=random.uniform(0.4, 1.8),
            life=random.uniform(0.15, 0.4), color=color,
            size=random.uniform(0.015, 0.035), gravity=4.0))

def spawn_smoke(x, y, count=14, color=(70, 65, 60), power=1.2):
    for _ in range(count):
        a = random.uniform(0, math.tau)
        sp = random.uniform(0.1, power)
        add_particle(Particle(
            x + random.uniform(-0.2, 0.2), y + random.uniform(-0.2, 0.2),
            vx=math.cos(a) * sp, vy=math.sin(a) * sp,
            z=random.uniform(0.1, 0.6), vz=random.uniform(0.2, 0.8),
            life=random.uniform(0.6, 1.4), color=color,
            size=random.uniform(0.06, 0.13), gravity=-0.25))

# ============================ 敌人 ============================
class Enemy:
    def __init__(self, x, y, kind):
        self.x, self.y = x, y
        self.kind = kind
        stats = ENEMY_STATS[kind]
        self.max_hp = stats['hp']
        self.hp = stats['hp']
        self.alive = True
        self.awake = False
        self.attack_cd = random.uniform(0.6, 1.6)
        self.hit_flash = 0.0
        self.attack_anim = 0.0
        self.death_t = 0.0
        self.bob = random.uniform(0, math.tau)
        self.phase = 1
        self.summon_stage = 0
        self.shoot_cd = random.uniform(0.8, 1.8)

# ============================ 游戏状态 ============================
class GameState:
    def __init__(self):
        self.level_index = 0
        self.level = LEVELS[0]
        self.posX, self.posY = 2.5, 1.5
        self.dirX, self.dirY = 0.0, 1.0
        self.planeX, self.planeY = PLANE_LEN, 0.0
        self.hp = 100
        self.weapons = ['pistol', 'rifle']
        self.weapon = DEFAULT_WEAPON
        self.mags = {w: WEAPONS[w]['mag'] for w in WEAPON_ORDER}
        self.reserve = {w: 0 for w in WEAPON_ORDER}
        self.reserve['pistol'] = 24
        self.reserve['rifle'] = 50
        self.mag_size = WEAPONS[DEFAULT_WEAPON]['mag']
        self.reload_dur = WEAPONS[DEFAULT_WEAPON]['reload']
        self.mag = self.mags[DEFAULT_WEAPON]
        self.ammo = self.reserve[DEFAULT_WEAPON]
        self.reloading = False
        self.reload_t = 0.0
        self.reload_stage = 0
        self.score = 0
        self.kills = 0
        self.treasures = 0
        self.shoot_cd = 0.0
        self.hurt_flash = 0.0
        self.state = "playing"
        self.enemies = []
        self.projectiles = []
        self.particles = []
        self.zbuf = [0.0] * W
        self.t = 0.0
        self.time_played = 0.0
        self.keys_gold = 0
        self.keys_silver = 0
        self.boss = None
        self.boss_defeated = False
        self.boss_bar_alpha = 0.0
        self.end_timer = None
        self.show_map = True
        self.show_debug = False
        self.checkpoint = None
        # 动画 / 反馈
        self.recoil = 0.0
        self.muzzle = 0.0
        self.move_amt = 0.0
        self.walk_phase = 0.0
        self.sway = 0.0
        self.strafe_amt = 0.0
        self.hitmarker = 0.0
        self.hit_kill = False
        self.empty_flash = 0.0
        self.weapon_switch_t = 0.0
        self.shake_t = 0.0
        self.shake_pow = 0.0
        self.shake_x = 0
        self.shake_y = 0
        self.fade = 0.0
        self.banner_title = ""
        self.banner_sub = ""
        self.banner_timer = 0.0
        self.toast_text = ""
        self.toast_color = (255, 220, 120)
        self.toast_timer = 0.0
        self.confetti = []

gs = GameState()

def rotate(a):
    c, s = math.cos(a), math.sin(a)
    gs.dirX, gs.dirY = gs.dirX * c - gs.dirY * s, gs.dirX * s + gs.dirY * c
    gs.planeX, gs.planeY = gs.planeX * c - gs.planeY * s, gs.planeX * s + gs.planeY * c

def kd(k):
    """双保险按键检测：事件跟踪 + 状态查询"""
    if held_keys.get(k, False):
        return True
    try:
        return pygame.key.get_pressed()[k]
    except Exception:
        return False

def show_toast(text, color=(255, 220, 120), duration=2.0):
    if gs is None:
        return
    gs.toast_text = text
    gs.toast_color = color
    gs.toast_timer = duration

def save_weapon_state():
    """把当前弹匣 / 备弹写回武器存档。"""
    if gs.weapon:
        gs.mags[gs.weapon] = gs.mag
        gs.reserve[gs.weapon] = gs.ammo

def sync_weapon_state():
    """按当前武器同步 HUD 使用的弹匣 / 备弹字段。"""
    st = WEAPONS[gs.weapon]
    gs.mag_size = st['mag']
    gs.reload_dur = st['reload']
    gs.mag = max(0, min(gs.mag_size, gs.mags.get(gs.weapon, gs.mag_size)))
    gs.ammo = max(0, gs.reserve.get(gs.weapon, 0))

def switch_weapon(name, quiet=False):
    if name not in gs.weapons or name == gs.weapon:
        return False
    save_weapon_state()
    gs.weapon = name
    sync_weapon_state()
    gs.reloading = False
    gs.reload_t = 0.0
    gs.reload_stage = 0
    gs.shoot_cd = max(gs.shoot_cd, 0.18)
    gs.weapon_switch_t = 0.28
    play(SND_SWITCH)
    if not quiet:
        show_toast(f"切换武器：{WEAPONS[name]['name']}", (220, 230, 255), 1.0)
    return True

def cycle_weapon(step):
    if len(gs.weapons) < 2:
        return False
    i = gs.weapons.index(gs.weapon) if gs.weapon in gs.weapons else 0
    return switch_weapon(gs.weapons[(i + step) % len(gs.weapons)])

def weapon_slot():
    return gs.weapons.index(gs.weapon) + 1 if gs.weapon in gs.weapons else 0

def add_ammo(weapon, amount):
    save_weapon_state()
    gs.reserve[weapon] = max(0, gs.reserve.get(weapon, 0) + amount)
    if weapon == gs.weapon:
        gs.ammo = gs.reserve[weapon]

def snapshot_stats():
    save_weapon_state()
    return {
        'hp': gs.hp, 'ammo': gs.ammo, 'mag': gs.mag, 'score': gs.score,
        'kills': gs.kills, 'treasures': gs.treasures,
        'keys_gold': gs.keys_gold, 'keys_silver': gs.keys_silver,
        'time_played': gs.time_played,
        'weapon': gs.weapon, 'weapons': list(gs.weapons),
        'mags': dict(gs.mags), 'reserve': dict(gs.reserve),
    }

def restore_stats(cp):
    gs.hp = cp['hp']
    gs.score = cp['score']
    gs.kills = cp['kills']
    gs.treasures = cp['treasures']
    gs.keys_gold = cp['keys_gold']
    gs.keys_silver = cp['keys_silver']
    gs.time_played = cp.get('time_played', 0.0)
    gs.weapons = list(cp.get('weapons', gs.weapons))
    if cp.get('weapon') in gs.weapons:
        gs.weapon = cp['weapon']
    gs.mags = dict(cp.get('mags', gs.mags))
    gs.reserve = dict(cp.get('reserve', gs.reserve))
    sync_weapon_state()
    if 'mags' not in cp:
        gs.mag = max(0, min(gs.mag_size, cp.get('mag', gs.mag_size)))
    if 'reserve' not in cp:
        gs.ammo = cp.get('ammo', gs.ammo)

def load_level(index, keep_stats=True, apply_bonus=True):
    """载入关卡。keep_stats=False 时重置全部数值。"""
    index = max(0, min(len(LEVELS) - 1, index))
    lv = LEVELS[index]

    if not keep_stats:
        gs.hp = 100
        gs.weapons = ['pistol', 'rifle']
        gs.weapon = DEFAULT_WEAPON
        gs.mags = {w: WEAPONS[w]['mag'] for w in WEAPON_ORDER}
        gs.reserve = {w: 0 for w in WEAPON_ORDER}
        gs.reserve['pistol'] = 24
        gs.reserve['rifle'] = 50
        gs.score = 0
        gs.kills = 0
        gs.treasures = 0
        gs.keys_gold = 0
        gs.keys_silver = 0
        gs.time_played = 0.0

    grid[:] = [list(row) for row in lv["map"]]

    gs.level_index = index
    gs.level = lv
    sx, sy, dx, dy = lv["start"]
    gs.posX, gs.posY = sx, sy
    gs.dirX, gs.dirY = dx, dy
    gs.planeX = dy * PLANE_LEN
    gs.planeY = -dx * PLANE_LEN

    gs.enemies = [Enemy(x, y, k) for (x, y, k) in lv.get("enemies", [])]
    gs.boss = None
    if lv.get("boss"):
        bx, by = lv["boss_pos"]
        boss = Enemy(bx, by, 'boss')
        gs.enemies.append(boss)
        gs.boss = boss

    gs.projectiles = []
    gs.particles = []
    gs.end_timer = None
    gs.boss_defeated = False
    gs.boss_bar_alpha = 0.0
    gs.state = "playing"
    gs.shoot_cd = 0.0
    gs.hurt_flash = 0.0
    gs.recoil = 0.0
    gs.muzzle = 0.0
    gs.move_amt = 0.0
    gs.walk_phase = 0.0
    gs.sway = 0.0
    gs.strafe_amt = 0.0
    gs.hitmarker = 0.0
    gs.hit_kill = False
    gs.empty_flash = 0.0
    gs.weapon_switch_t = 0.0
    gs.reloading = False
    gs.reload_t = 0.0
    gs.reload_stage = 0
    if not keep_stats:
        sync_weapon_state()
    gs.shake_t = 0.0
    gs.shake_pow = 0.0
    gs.shake_x = gs.shake_y = 0
    gs.fade = 1.0
    gs.banner_title = lv["name"]
    gs.banner_sub = lv["subtitle"]
    gs.banner_timer = 3.4
    gs.toast_text = ""
    gs.toast_timer = 0.0
    gs.confetti = []

    if apply_bonus and index > 0:
        gs.hp = min(100, gs.hp + 15)
        add_ammo(gs.weapon, 20)
        show_toast("关卡补给：生命 +15   弹药 +20", (130, 240, 160), 2.6)
    play(SND_LEVEL)

def start_game(level_index=0):
    held_keys.clear()
    gs.__init__()
    load_level(level_index, keep_stats=False, apply_bonus=False)
    gs.reserve['rifle'] = 60 + 20 * level_index
    gs.reserve['pistol'] = 24
    gs.mags['rifle'] = WEAPONS['rifle']['mag']
    gs.mags['pistol'] = WEAPONS['pistol']['mag']
    sync_weapon_state()
    gs.checkpoint = snapshot_stats()
    pygame.event.clear()
    pygame.mouse.set_visible(False)
    pygame.event.set_grab(True)
    try:
        pygame.key.stop_text_input()
    except Exception:
        pass
    pygame.mouse.get_rel()
    pygame.event.pump()

def retry_level():
    if gs is None:
        return
    cp = gs.checkpoint or snapshot_stats()
    restore_stats(cp)
    idx = gs.level_index
    load_level(idx, keep_stats=True, apply_bonus=False)
    gs.checkpoint = snapshot_stats()
    pygame.event.clear()
    pygame.mouse.set_visible(False)
    pygame.event.set_grab(True)
    try:
        pygame.key.stop_text_input()
    except Exception:
        pass
    pygame.mouse.get_rel()
    pygame.event.pump()

def advance_level():
    if gs is None:
        return False
    nxt = gs.level_index + 1
    if nxt >= len(LEVELS):
        return False
    load_level(nxt, keep_stats=True, apply_bonus=True)
    gs.checkpoint = snapshot_stats()
    pygame.event.clear()
    pygame.mouse.set_visible(False)
    pygame.event.set_grab(True)
    try:
        pygame.key.stop_text_input()
    except Exception:
        pass
    pygame.mouse.get_rel()
    pygame.event.pump()
    return True

# ============================ 玩家动作 ============================
def hurt_player(dmg):
    if gs.state != "playing":
        return
    gs.hp -= dmg
    gs.hurt_flash = 0.35
    gs.shake_t = 0.26
    gs.shake_pow = max(gs.shake_pow, 5.0)
    play(SND_HURT)
    if gs.hp <= 0:
        gs.hp = 0
        gs.state = "dead"

def reload_weapon():
    """开始换弹。返回是否成功。"""
    if gs.state != "playing" or gs.reloading:
        return False
    if gs.mag >= gs.mag_size:
        return False
    if gs.ammo <= 0:
        play(SND_EMPTY)
        gs.empty_flash = 0.3
        show_toast("没有备用弹药", (255, 140, 110), 1.2)
        return False
    gs.reloading = True
    gs.reload_t = 0.0
    gs.reload_stage = 0
    gs.empty_flash = 0.0
    play(SND_RELOAD)
    return True

def update_reload(dt):
    gs.reload_t += dt
    if gs.reload_stage == 0 and gs.reload_t >= gs.reload_dur * 0.55:
        gs.reload_stage = 1
        play(SND_RELOAD_IN)
    if gs.reload_t >= gs.reload_dur:
        need = gs.mag_size - gs.mag
        take = min(need, gs.ammo)
        gs.mag += take
        gs.ammo -= take
        gs.reloading = False
        gs.reload_stage = 2
        play(SND_RELOAD_DONE)

def update_player(dt):
    if gs.reloading:
        update_reload(dt)
    if gs.weapon_switch_t > 0:
        gs.weapon_switch_t = max(0.0, gs.weapon_switch_t - dt)

    # 冲锋枪支持按住左键 / 空格连发
    if WEAPONS[gs.weapon]['auto'] and gs.state == "playing":
        try:
            held_fire = pygame.mouse.get_pressed()[0] or kd(pygame.K_SPACE)
        except Exception:
            held_fire = kd(pygame.K_SPACE)
        if held_fire:
            shoot()

    mx, _ = pygame.mouse.get_rel()
    mx = max(-90, min(90, mx))
    turn = 0.0
    if mx:
        turn = -mx * 0.0022
        rotate(turn)
    gs.sway = max(-9.0, min(9.0, gs.sway + mx * 0.30))

    rot_speed = 2.4 * dt
    if kd(pygame.K_LEFT):
        rotate(-rot_speed); gs.sway -= 6 * dt
    if kd(pygame.K_RIGHT):
        rotate(rot_speed); gs.sway += 6 * dt
    gs.sway *= max(0.0, 1.0 - dt * 7.0)

    forward = strafe = 0.0
    if kd(pygame.K_w) or kd(pygame.K_UP):   forward += 1
    if kd(pygame.K_s) or kd(pygame.K_DOWN): forward -= 1
    if kd(pygame.K_d): strafe += 1
    if kd(pygame.K_a): strafe -= 1

    strafe_dir = 1.0 if strafe > 0 else (-1.0 if strafe < 0 else 0.0)
    gs.strafe_amt += (strafe_dir - gs.strafe_amt) * min(1.0, dt * 8.0)

    moving = bool(forward or strafe)
    target = 1.0 if moving else 0.0
    gs.move_amt += (target - gs.move_amt) * min(1.0, dt * 9.0)
    sprint = 1.4 if (kd(pygame.K_LSHIFT) or kd(pygame.K_RSHIFT)) else 1.0
    if moving:
        gs.walk_phase += dt * 11.0 * sprint
    else:
        gs.walk_phase += dt * 2.0

    if moving:
        n = math.hypot(forward, strafe)
        forward /= n; strafe /= n
        speed = 3.0 * sprint * dt
        nx = (gs.dirX * forward + gs.planeX / PLANE_LEN * strafe) * speed
        ny = (gs.dirY * forward + gs.planeY / PLANE_LEN * strafe) * speed
        if can_stand(gs.posX + nx, gs.posY): gs.posX += nx
        if can_stand(gs.posX, gs.posY + ny): gs.posY += ny

# 敌人掉落表：字符, 权重
LOOT_TABLES = {
    'guard': (('A', 55), ('P', 28), ('T', 17)),
    'ss':    (('A', 38), ('P', 24), ('S', 20), ('T', 18)),
    'elite': (('A', 28), ('P', 28), ('S', 22), ('Q', 22)),
}

def _near_free_cell(x, y):
    """找敌人附近的空地板格，用于放置掉落物。"""
    mx, my = int(x), int(y)
    if 0 <= mx < MAP_W and 0 <= my < MAP_H and grid[my][mx] == '.':
        return mx, my
    best = None
    best_d = 1e9
    for oy in range(-2, 3):
        for ox in range(-2, 3):
            nx, ny = mx + ox, my + oy
            if not (0 <= nx < MAP_W and 0 <= ny < MAP_H):
                continue
            if grid[ny][nx] != '.':
                continue
            if not los(x, y, nx + 0.5, ny + 0.5):
                continue
            d = ox * ox + oy * oy
            if d < best_d:
                best_d, best = d, (nx, ny)
    return best

def drop_loot(e):
    """普通士兵死亡必掉补给；精英有较大概率掉新武器。"""
    table = LOOT_TABLES.get(e.kind)
    if not table:
        return
    chars = [t[0] for t in table]
    weights = [t[1] for t in table]
    c = random.choices(chars, weights=weights, k=1)[0]
    cell = _near_free_cell(e.x, e.y)
    if cell is None:
        return
    grid[cell[1]][cell[0]] = c
    spawn_sparks(cell[0] + 0.5, cell[1] + 0.5, 6, (255, 220, 130), 1.3)

def _find_target(dx, dy, max_dist):
    best, best_d = None, 1e9
    cos_limit = math.cos(math.radians(7.5))
    for e in gs.enemies:
        if not e.alive:
            continue
        ex, ey = e.x - gs.posX, e.y - gs.posY
        d = math.hypot(ex, ey)
        if d > max_dist or d < 1e-6:
            continue
        if (ex * dx + ey * dy) / d < cos_limit:
            continue
        if not los(gs.posX, gs.posY, e.x, e.y):
            continue
        if d < best_d:
            best_d, best = d, e
    return best

def _hit_enemy(e, dmg):
    e.hp -= dmg
    e.hit_flash = 0.16
    e.awake = True
    gs.hitmarker = 0.18
    spawn_blood(e.x, e.y, 9 if e.kind != 'boss' else 14,
                (230, 40, 40) if e.kind == 'boss' else (165, 20, 20))
    if e.kind == 'boss':
        spawn_sparks(e.x, e.y, 10, (255, 210, 80), 2.2)
        gs.shake_t = max(gs.shake_t, 0.12)
        gs.shake_pow = max(gs.shake_pow, 2.6)
    if e.hp <= 0:
        e.hp = 0
        e.alive = False
        e.death_t = 0.55 if e.kind == 'boss' else 0.40
        gs.hit_kill = True
        gs.kills += 1
        gs.score += ENEMY_STATS[e.kind]['score']
        spawn_blood(e.x, e.y, 26 if e.kind == 'boss' else 18,
                    (165, 20, 20), 3.4)
        play(SND_DIE)
        if e.kind == 'boss':
            gs.shake_t = 0.7
            gs.shake_pow = 9.0
            play(SND_BOSS_DIE)
        else:
            drop_loot(e)

def shoot():
    st = WEAPONS[gs.weapon]
    if gs.state != "playing" or gs.shoot_cd > 0 or gs.reloading:
        return
    if gs.mag <= 0:
        play(SND_EMPTY)
        gs.empty_flash = 0.25
        if gs.ammo > 0:
            reload_weapon()
        return
    gs.mag -= 1
    gs.shoot_cd = st['cooldown']
    gs.recoil = st['recoil']
    gs.muzzle = 0.085 if st['pellets'] > 1 else 0.075
    gs.hit_kill = False
    gs.shake_t = max(gs.shake_t, 0.10)
    gs.shake_pow = max(gs.shake_pow, 1.6 + st['recoil'])
    play(st['sound'] or SND_SHOOT)

    base = math.atan2(gs.dirY, gs.dirX)
    for _ in range(st['pellets']):
        off = random.uniform(-st['spread'], st['spread'])
        dx, dy = math.cos(base + off), math.sin(base + off)
        best = _find_target(dx, dy, st['range'])
        if best:
            _hit_enemy(best, random.randint(*st['dmg']))
        else:
            d = wall_hit_distance(gs.posX, gs.posY, dx, dy, st['range'])
            if d < st['range'] - 0.5:
                spawn_sparks(gs.posX + dx * d, gs.posY + dy * d,
                             5 if st['pellets'] > 1 else 7, (255, 205, 110), 1.8)

    if gs.mag == 0 and gs.ammo > 0:
        reload_weapon()

def try_open_door():
    best, best_d = None, 1e9
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            mx = int(gs.posX) + dx
            my = int(gs.posY) + dy
            if 0 <= mx < MAP_W and 0 <= my < MAP_H and grid[my][mx] in ('D', '1', '2'):
                cx, cy = mx + 0.5, my + 0.5
                d = math.hypot(cx - gs.posX, cy - gs.posY)
                if d < 1.7 and d < best_d:
                    best_d, best = d, (mx, my)
    if not best:
        return
    mx, my = best
    c = grid[my][mx]
    if c == 'D':
        grid[my][mx] = 'd'
        play(SND_DOOR)
    elif c == '1':
        if gs.keys_gold > 0:
            gs.keys_gold -= 1
            grid[my][mx] = 'd'
            play(SND_KEY)
            show_toast("金门已打开", (255, 220, 100))
        else:
            play(SND_LOCKED)
            show_toast("需要金钥匙", (255, 150, 110))
    elif c == '2':
        if gs.keys_silver > 0:
            gs.keys_silver -= 1
            grid[my][mx] = 'd'
            play(SND_KEY)
            show_toast("银门已打开", (210, 220, 240))
        else:
            play(SND_LOCKED)
            show_toast("需要银钥匙", (255, 150, 110))

def pickup_weapon(name):
    st = WEAPONS[name]
    if name in gs.weapons:
        add_ammo(name, st['pickup'])
        show_toast(f"{st['name']} 备用弹药 +{st['pickup']}", (255, 220, 100), 1.2)
        return
    gs.weapons.append(name)
    gs.weapons.sort(key=WEAPON_ORDER.index)
    gs.mags[name] = st['mag']
    gs.reserve[name] = st['pickup']
    switch_weapon(name, quiet=True)
    show_toast(f"获得武器：{st['name']}  按 {weapon_slot()} 键切换",
               (160, 230, 255), 2.0)

def check_pickup():
    mx, my = int(gs.posX), int(gs.posY)
    if not (0 <= mx < MAP_W and 0 <= my < MAP_H):
        return
    c = grid[my][mx]
    if c == 'P':
        if gs.hp >= 100:
            show_toast("生命值已满", (200, 200, 200), 1.0)
            return
        gs.hp = min(100, gs.hp + 25)
        grid[my][mx] = '.'
        play(SND_PICKUP)
        show_toast("医疗包 +25 生命", (130, 240, 160), 1.2)
    elif c == 'A':
        amount = WEAPONS[gs.weapon]['pickup']
        add_ammo(gs.weapon, amount)
        grid[my][mx] = '.'
        play(SND_PICKUP)
        show_toast(f"{WEAPONS[gs.weapon]['name']} 备用弹药 +{amount}",
                   (255, 220, 100), 1.2)
    elif c == 'T':
        gs.treasures += 1
        gs.score += 500
        grid[my][mx] = '.'
        play(SND_PICKUP)
        show_toast("机密文件 +500 分", (255, 230, 120), 1.2)
    elif c == 'K':
        gs.keys_gold += 1
        grid[my][mx] = '.'
        play(SND_KEY)
        show_toast("获得金钥匙", (255, 220, 100), 1.5)
    elif c == 'L':
        gs.keys_silver += 1
        grid[my][mx] = '.'
        play(SND_KEY)
        show_toast("获得银钥匙", (210, 220, 240), 1.5)
    elif c == 'S':
        grid[my][mx] = '.'
        play(SND_PICKUP)
        pickup_weapon('smg')
    elif c == 'Q':
        grid[my][mx] = '.'
        play(SND_PICKUP)
        pickup_weapon('shotgun')

# ============================ 敌人 AI ============================
def boss_summon(b, kinds, line):
    if not b.alive:
        return
    spawned = 0
    for kind in kinds:
        pos = random_open_near(b.x, b.y, 2.5, 5.8)
        if pos:
            e = Enemy(pos[0], pos[1], kind)
            e.awake = True
            e.attack_cd = random.uniform(0.4, 1.2)
            gs.enemies.append(e)
            spawn_smoke(pos[0], pos[1], 8, (80, 60, 55), 1.4)
            spawned += 1
    if spawned:
        play(SND_SUMMON)
        show_toast(line, (255, 150, 120), 2.6)

def update_boss(b, dt):
    if not b.alive:
        return
    dx, dy = gs.posX - b.x, gs.posY - b.y
    dist = math.hypot(dx, dy) + 1e-9
    if not b.awake:
        if dist < 15.0 and los(b.x, b.y, gs.posX, gs.posY):
            b.awake = True
            play(SND_ALERT)
            show_toast("Chiang Kai Shek：你们这些叛军，休想踏进总统府！", (255, 190, 110), 3.6)
        else:
            return

    ratio = b.hp / max(1, b.max_hp)
    phase = 1 if ratio > 0.66 else 2 if ratio > 0.33 else 3
    if phase != b.phase:
        b.phase = phase
        if phase == 2 and b.summon_stage < 1:
            b.summon_stage = 1
            boss_summon(b, ('guard', 'guard'), "Chiang Kai Shek：卫兵！给我挡住他们！")
        elif phase == 3 and b.summon_stage < 2:
            b.summon_stage = 2
            boss_summon(b, ('ss', 'elite'), "Chiang Kai Shek：岂有此理……岂有此理！")
            show_toast("Chiang Kai Shek 进入暴怒状态！", (255, 90, 80), 2.4)
            gs.shake_t = 0.5
            gs.shake_pow = 6.0

    speed = 1.05 + 0.22 * (phase - 1)
    if dist > 2.1:
        nx = b.x + dx / dist * speed * dt
        ny = b.y + dy / dist * speed * dt
        # 侧移，让 Boss 不像是直线贴脸
        strafe = math.sin(gs.t * 1.4 + b.bob) * 0.45
        nx += (-dy / dist) * strafe * dt
        ny += (dx / dist) * strafe * dt
        if can_stand(nx, b.y, 0.32): b.x = nx
        if can_stand(b.x, ny, 0.32): b.y = ny
    elif dist < 1.25:
        nx = b.x - dx / dist * speed * dt * 0.7
        ny = b.y - dy / dist * speed * dt * 0.7
        if can_stand(nx, b.y, 0.32): b.x = nx
        if can_stand(b.x, ny, 0.32): b.y = ny

    b.attack_cd -= dt
    b.shoot_cd -= dt
    in_los = los(b.x, b.y, gs.posX, gs.posY)

    if dist <= 2.35 and b.attack_cd <= 0 and in_los:
        b.attack_cd = 1.15
        b.attack_anim = 0.32
        hurt_player(random.randint(14 + phase * 3, 20 + phase * 4))
        spawn_sparks(gs.posX, gs.posY, 6, (255, 80, 60), 1.8)

    if 2.3 < dist < 16.0 and b.shoot_cd <= 0 and in_los:
        b.shoot_cd = max(0.75, 1.9 - 0.30 * phase)
        b.attack_anim = 0.28
        a = math.atan2(dy, dx) + random.uniform(-0.07, 0.07)
        gs.projectiles.append(Projectile(
            b.x + math.cos(a) * 0.45, b.y + math.sin(a) * 0.45,
            math.cos(a), math.sin(a),
            speed=5.2 + 0.7 * phase,
            damage=random.randint(9, 14) + phase * 2))
        play(SND_BOSS_SHOOT)
        spawn_sparks(b.x + math.cos(a) * 0.5, b.y + math.sin(a) * 0.5, 4, (255, 160, 60), 1.2)

def update_enemies(dt):
    for e in list(gs.enemies):
        if e.hit_flash > 0: e.hit_flash -= dt
        if e.attack_anim > 0: e.attack_anim -= dt
        if not e.alive:
            if e.death_t > 0: e.death_t = max(0.0, e.death_t - dt)
            continue

        if e.kind == 'boss':
            update_boss(e, dt)
            continue

        dx, dy = gs.posX - e.x, gs.posY - e.y
        dist = math.hypot(dx, dy) + 1e-9
        if not e.awake:
            if dist < 13 and los(e.x, e.y, gs.posX, gs.posY):
                e.awake = True
                play(SND_ALERT)
            else:
                continue

        stats = ENEMY_STATS[e.kind]
        if dist > stats['range']:
            spd = stats['speed'] * dt
            nx = e.x + dx / dist * spd
            ny = e.y + dy / dist * spd
            if can_stand(nx, e.y, 0.25): e.x = nx
            if can_stand(e.x, ny, 0.25): e.y = ny
        else:
            e.attack_cd -= dt
            if e.attack_cd <= 0:
                e.attack_cd = random.uniform(0.9, 1.6)
                if los(e.x, e.y, gs.posX, gs.posY):
                    e.attack_anim = 0.28
                    hurt_player(random.randint(*stats['dmg']))

    # 玩家死亡
    if gs.hp <= 0:
        gs.hp = 0
        gs.state = "dead"
        return

    # 通关 / 清场
    if gs.boss is not None:
        if not gs.boss.alive:
            if not gs.boss_defeated:
                on_boss_defeated()
            if gs.end_timer is None:
                gs.end_timer = 1.8
            else:
                gs.end_timer -= dt
                if gs.end_timer <= 0:
                    gs.state = "win"
    else:
        if all(not e.alive for e in gs.enemies):
            if gs.end_timer is None:
                gs.end_timer = 0.85
            else:
                gs.end_timer -= dt
                if gs.end_timer <= 0:
                    gs.state = "cleared"

def on_boss_defeated():
    if gs.boss_defeated:
        return
    gs.boss_defeated = True
    b = gs.boss
    if b is not None:
        spawn_blood(b.x, b.y, 46, (150, 18, 18), 4.2)
        spawn_sparks(b.x, b.y, 38, (255, 200, 80), 4.0)
        spawn_smoke(b.x, b.y, 30, (80, 60, 55), 2.0)
    for e in gs.enemies:
        if e.alive and e is not b:
            e.alive = False
            e.hp = 0
            e.death_t = 0.4
            spawn_blood(e.x, e.y, 12, (150, 18, 18), 2.6)
    gs.projectiles.clear()
    gs.shake_t = 0.9
    gs.shake_pow = 10.0
    show_toast("Chiang Kai Shek 已被击败！", (255, 220, 100), 3.0)

def update_projectiles(dt):
    for p in list(gs.projectiles):
        if not p.alive:
            continue
        p.life -= dt
        if p.life <= 0:
            p.alive = False
            continue
        step = p.speed * dt
        n = max(1, int(step / 0.09))
        for _ in range(n):
            p.x += p.dx * step / n
            p.y += p.dy * step / n
            if is_wall(p.x, p.y):
                p.alive = False
                spawn_sparks(p.x, p.y, 8, (255, 150, 60), 2.2)
                break
            if math.hypot(p.x - gs.posX, p.y - gs.posY) < 0.36:
                p.alive = False
                hurt_player(p.damage)
                spawn_sparks(p.x, p.y, 10, (255, 80, 60), 2.4)
                gs.shake_t = max(gs.shake_t, 0.22)
                gs.shake_pow = max(gs.shake_pow, 4.0)
                break
        if p.alive:
            p.trail -= dt
            if p.trail <= 0:
                p.trail = 0.035
                add_particle(Particle(
                    p.x, p.y, vx=random.uniform(-0.2, 0.2), vy=random.uniform(-0.2, 0.2),
                    z=0.52, vz=0.0, life=0.18, color=(255, 120, 40),
                    size=0.025, gravity=0.0))
    gs.projectiles = [p for p in gs.projectiles if p.alive]

def update_particles(dt):
    alive = []
    for p in gs.particles:
        p.update(dt)
        if p.life > 0:
            alive.append(p)
    gs.particles = alive
