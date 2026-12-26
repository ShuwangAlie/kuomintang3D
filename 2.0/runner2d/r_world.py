"""2.0 横板跑酷模式 —— 物理、投掷炸药、爆炸、墓刷日军小人与 BOSS 汪警卫关卡逻辑。"""
import math, random
from r_settings import (
    GRAVITY, MOVE_SPEED, MOVE_ACCEL, MOVE_FRICTION, JUMP_VY, DOUBLE_JUMP_VY,
    COYOTE_TIME, JUMP_BUFFER, PLAYER_W, PLAYER_H, PLAYER_MAX_HP, INVULN_TIME,
    WIN_W, CHARGE_MIN, CHARGE_MAX, CHARGE_TIME, THROW_VY,
    CAM_LEAD, CAM_SMOOTH, SPRINT_MULT,
    EXPLOSIVES, EXPLOSIVE_ORDER, ZOMBIE_STATS, BOSS_NAME, BOSS_STATS,
    SND_THROW, SND_JUMP, SND_LAND, SND_EXPLODE, SND_SMALL_EXPLODE, SND_FIRE,
    SND_STONE, SND_HURT, SND_PICKUP, SND_SPAWN, SND_LEVEL, SND_DIE, SND_ZOMBIE,
    SND_LASER, SND_LASER_CHARGE, SND_BARK, SND_BOSS_SPAWN,
    play,
)
from r_levels import LEVELS, THEMES

MAX_ZOMBIES = 34

# 由 r_start.py 每帧填充的输入状态
INPUT = {
    'left': False, 'right': False, 'sprint': False,
    'jump_pressed': False,
    'throw_down': False, 'throw_released': False,
    'switch': None,   # 炸药名或 None
    'cycle': 0,       # 滚轮/键盘切换方向
}


class Particle:
    __slots__ = ('x', 'y', 'vx', 'vy', 'life', 'max_life', 'color', 'size', 'gravity')
    def __init__(self, x, y, vx, vy, life, color, size=3, gravity=600):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.color, self.size, self.gravity = color, size, gravity


class Tomb:
    def __init__(self, x, bottom, hp, interval, pool, style=0):
        self.x, self.bottom = x, bottom
        self.w, self.h = 48, 72
        self.hp = self.max_hp = hp
        self.interval = interval
        self.pool = pool
        self.style = style
        self.alive = True
        self.spawn_cd = 0.45 + random.uniform(0, 0.6)
        self.hit_flash = 0.0

    @property
    def rect(self):
        return (self.x - self.w // 2, self.bottom - self.h, self.w, self.h)

    @property
    def cx(self):
        return float(self.x)

    @property
    def cy(self):
        return self.bottom - self.h * 0.5


class Zombie:
    def __init__(self, kind, x, bottom):
        st = ZOMBIE_STATS[kind]
        self.kind = kind
        self.w, self.h = st['w'], st['h']
        self.x, self.y = x - self.w * 0.5, bottom - self.h
        self.vx, self.vy = -st['speed'], 0.0
        self.hp = self.max_hp = st['hp']
        self.speed = st['speed']
        self.dmg = st['dmg']
        self.on_ground = False
        self.alive = True
        self.anim_t = random.uniform(0, 1)
        self.hit_flash = 0.0
        self.attack_cd = 0.0
        self.death_t = 0.0
        self.jump_cd = random.uniform(0.5, 1.5)
        self.facing = -1
        self.ability_cd = random.uniform(0.6, 1.6)
        self.rally_t = 0.0
        self.charge_t = 0.0


class ZombieProjectile:
    def __init__(self, x, y, vx, vy, dmg=12):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.dmg = dmg
        self.r = 7
        self.life = 3.0
        self.spin = 0.0
        self.alive = True


class Explosive:
    def __init__(self, kind, x, y, vx, vy, radius=None, damage=None, is_child=False):
        st = EXPLOSIVES[kind]
        self.kind = kind
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.r = 9 if not is_child else 7
        self.radius = radius if radius is not None else st['radius']
        self.damage = damage if damage is not None else st['damage']
        self.fuse = self.fuse_max = st['fuse']
        self.behavior = st['kind']
        self.is_child = is_child
        self.spin = 0.0
        self.alive = True
        self.split = False
        self.bounced = False


class Fire:
    def __init__(self, x, y, radius, life, dps):
        self.x, self.y = x, y
        self.radius = radius
        self.life = life
        self.max_life = life
        self.dps = dps
        self.tick = 0.0


class Pickup:
    def __init__(self, x, y, kind):
        self.x, self.y, self.kind = x, y, kind
        self.taken = False
        self.bob = random.uniform(0, math.tau)


class Boss:
    """最终 BOSS「汪警卫」：地图尽头的小狗，蓄力后双眼发射激光。"""
    def __init__(self, level_index):
        st = BOSS_STATS
        lv = LEVELS[level_index]
        self.w, self.h = st['w'], st['h']
        self.x = lv['width'] - 280
        self.y = 520 - self.h
        self.vx, self.vy = 0.0, 0.0
        self.hp = self.max_hp = st['hp_base'] + level_index * st['hp_per_level']
        self.alive = True
        self.on_ground = True
        self.facing = -1
        self.phase = 'idle'
        self.timer = st['laser_idle']
        self.charge_ratio = 0.0
        self.aim = math.pi
        self.laser = None  # (x1, y1, x2, y2)
        self.hit_flash = 0.0
        self.attack_cd = 0.0
        self.jump_cd = 0.4
        self.anim_t = 0.0

    @property
    def cx(self):
        return self.x + self.w * 0.5

    @property
    def cy(self):
        return self.y + self.h * 0.5

    @property
    def eye_x(self):
        return self.cx + self.facing * 11

    @property
    def eye_y(self):
        return self.y + 10


class GameState:
    def __init__(self):
        self.level_index = 0
        self.level = LEVELS[0]
        self.theme = THEMES[self.level['theme']]
        self.solids = []
        self.tombs = []
        self.zombies = []
        self.explosives = []
        self.projectiles = []
        self.fires = []
        self.particles = []
        self.pickups = []
        self.texts = []
        self.player = {}
        self.cam_x = 0.0
        self.score = 0
        self.kills = 0
        self.tombs_destroyed = 0
        self.state = 'playing'
        self.t = 0.0
        self.time_played = 0.0
        self.shake_t = 0.0
        self.shake_pow = 0.0
        self.hurt_flash = 0.0
        self.toast = ''
        self.toast_t = 0.0
        self.weapon = EXPLOSIVE_ORDER[0]
        self.unlocked = list(EXPLOSIVE_ORDER[:2])
        self.ammo = {k: EXPLOSIVES[k]['ammo'] for k in EXPLOSIVE_ORDER}
        self.charging = False
        self.charge = 0.0
        self.throw_cd = 0.0
        # 最终 BOSS 状态
        self.boss = None
        self.boss_defeated = False
        self.boss_death_t = 0.0
        # 控制台调试开关（跨关保留）
        self.debug = {'god': False, 'noclip': False, 'speed_mult': 1.0}


gs = GameState()


def show_toast(text, duration=2.2):
    gs.toast = text
    gs.toast_t = duration


def add_particles(x, y, count, colors, power=220, life=0.6, size=4, gravity=700):
    if isinstance(colors[0], int):
        colors = [colors]
    for _ in range(count):
        a = random.uniform(0, math.tau)
        sp = random.uniform(power * 0.25, power)
        gs.particles.append(Particle(
            x, y, math.cos(a) * sp, math.sin(a) * sp - power * 0.25,
            random.uniform(life * 0.5, life), random.choice(colors),
            random.uniform(size * 0.6, size * 1.4), gravity))


def add_float_text(x, y, text, color=(255, 230, 120)):
    gs.texts.append([x, y, text, color, 1.1])


def _rects_overlap(ax, ay, aw, ah, bx, by, bw, bh):
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


def move_with_solids(ent, dt, w, h):
    """水平/竖直分离 AABB 碰撞，同时支持玩家 dict、日军小人与 BOSS 对象，返回是否落地。"""
    is_dict = isinstance(ent, dict)
    def get(k):
        return ent[k] if is_dict else getattr(ent, k)
    def put(k, v):
        if is_dict:
            ent[k] = v
        else:
            setattr(ent, k, v)

    put('x', get('x') + get('vx') * dt)
    if is_dict and get('noclip'):
        put('y', get('y') + get('vy') * dt)
        return True
    for (sx, sy, sw, sh) in gs.solids:
        if _rects_overlap(get('x'), get('y'), w, h, sx, sy, sw, sh):
            if get('vx') > 0:
                put('x', sx - w)
            elif get('vx') < 0:
                put('x', sx + sw)
            put('vx', 0.0)

    put('y', get('y') + get('vy') * dt)
    landed = False
    for (sx, sy, sw, sh) in gs.solids:
        if _rects_overlap(get('x'), get('y'), w, h, sx, sy, sw, sh):
            if get('vy') > 0:
                put('y', sy - h)
                landed = True
            elif get('vy') < 0:
                put('y', sy + sh)
            put('vy', 0.0)
    return landed


def load_level(index):
    index = max(0, min(len(LEVELS) - 1, index))
    lv = LEVELS[index]
    gs.level_index = index
    gs.level = lv
    gs.theme = THEMES[lv['theme']]
    gs.solids = [tuple(r) for r in lv['solids']]
    gs.tombs = [Tomb(x, by, hp, interval, pool, style=(i + index) % 3)
                for i, (x, by, hp, interval, pool) in enumerate(lv['tombs'])]
    gs.zombies = []
    gs.explosives = []
    gs.projectiles = []
    gs.fires = []
    gs.particles = []
    gs.texts = []
    gs.pickups = [Pickup(x, y, k) for (x, y, k) in lv['pickups']]
    gs.boss = None
    gs.boss_defeated = False
    gs.boss_death_t = 0.0
    gs.score = 0
    gs.kills = 0
    gs.tombs_destroyed = 0
    gs.t = 0.0
    gs.time_played = 0.0
    gs.shake_t = gs.shake_pow = gs.hurt_flash = 0.0
    gs.toast = lv['tip']
    gs.toast_t = 4.0
    gs.state = 'playing'

    sx, sy = lv['start']
    gs.player = {
        'x': sx, 'y': sy, 'vx': 0.0, 'vy': 0.0,
        'w': PLAYER_W, 'h': PLAYER_H,
        'facing': 1, 'on_ground': False,
        'hp': PLAYER_MAX_HP, 'invuln': 0.0,
        'coyote': 0.0, 'jump_buf': 0.0, 'jumps': 1,
        'pose': 'idle', 'pose_t': 0.0, 'anim_t': 0.0,
        'dust_cd': 0.0, 'sprint': False, 'noclip': False,
        'safe_x': sx, 'safe_y': sy,
    }
    gs.cam_x = max(0.0, sx - 220.0)
    gs.weapon = lv['unlocked'][0]
    gs.unlocked = list(lv['unlocked'])
    gs.ammo = {k: EXPLOSIVES[k]['ammo'] for k in EXPLOSIVE_ORDER}
    gs.charging = False
    gs.charge = 0.0
    gs.throw_cd = 0.0


def start_game(level_index=0):
    load_level(level_index)


def retry_level():
    load_level(gs.level_index)


def advance_level():
    if gs.level_index + 1 < len(LEVELS):
        load_level(gs.level_index + 1)
        return True
    return False


def switch_explosive(name):
    if name in gs.unlocked and name != gs.weapon:
        gs.weapon = name
        gs.charging = False
        gs.charge = 0.0
        show_toast(f"切换：{EXPLOSIVES[name]['name']}", 1.4)


def cycle_explosive(step):
    if not gs.unlocked:
        return
    i = gs.unlocked.index(gs.weapon) if gs.weapon in gs.unlocked else 0
    switch_explosive(gs.unlocked[(i + step) % len(gs.unlocked)])


def hurt_player(dmg, src_x=None):
    p = gs.player
    if gs.debug.get('god') or p['invuln'] > 0 or gs.state != 'playing':
        return
    p['hp'] = max(0, p['hp'] - dmg)
    p['invuln'] = INVULN_TIME
    gs.hurt_flash = 0.45
    gs.shake_t = 0.22
    gs.shake_pow = 5.0
    play(SND_HURT)
    add_float_text(p['x'] + p['w'] * 0.5, p['y'] - 10, f'-{dmg}', (255, 110, 100))
    if src_x is not None:
        p['vx'] = 210 if p['x'] < src_x else -210
        p['vy'] = -190
    if p['hp'] <= 0:
        gs.state = 'dead'
        play(SND_DIE)


def throw_explosive(power):
    if gs.throw_cd > 0 or gs.state != 'playing':
        return
    if gs.ammo[gs.weapon] <= 0:
        # 自动切到还有弹药的炸药
        alt = next((k for k in gs.unlocked if gs.ammo[k] > 0), None)
        if alt is None:
            show_toast('炸药包耗尽！寻找补给箱或按 R 重试', 2.0)
            play(SND_STONE)
            return
        switch_explosive(alt)
    kind = gs.weapon
    st = EXPLOSIVES[kind]
    gs.ammo[kind] -= 1
    gs.throw_cd = st['cooldown']
    p = gs.player
    t = max(0.0, min(1.0, power))
    speed = (CHARGE_MIN + (CHARGE_MAX - CHARGE_MIN) * t) * st['speed']
    x = p['x'] + p['w'] * 0.5 + p['facing'] * 16
    y = p['y'] + 18
    gs.explosives.append(Explosive(
        kind, x, y, p['facing'] * speed + p['vx'] * 0.25,
        THROW_VY * (0.72 + 0.38 * t)))
    p['pose'] = 'throw'
    p['pose_t'] = 0.24
    play(SND_THROW)


def _solid_at(x, y):
    for (sx, sy, sw, sh) in gs.solids:
        if sx <= x < sx + sw and sy <= y < sy + sh:
            return True
    return False


def update_player(dt):
    p = gs.player
    p['noclip'] = bool(gs.debug.get('noclip'))
    if p['invuln'] > 0:
        p['invuln'] -= dt
    if gs.throw_cd > 0:
        gs.throw_cd -= dt
    if p['pose_t'] > 0:
        p['pose_t'] -= dt
        if p['pose_t'] <= 0:
            p['pose'] = 'idle'

    # 左右移动（带加速度、摩擦与 Shift 冲刺）
    direction = (1 if INPUT['right'] else 0) - (1 if INPUT['left'] else 0)
    p['sprint'] = bool(INPUT['sprint'] and direction)
    max_speed = MOVE_SPEED * (SPRINT_MULT if p['sprint'] else 1.0) * gs.debug.get('speed_mult', 1.0)
    if direction:
        p['vx'] += direction * MOVE_ACCEL * dt
        p['vx'] = max(-max_speed, min(max_speed, p['vx']))
        p['facing'] = direction
    else:
        d = MOVE_FRICTION * dt
        p['vx'] = 0.0 if abs(p['vx']) <= d else p['vx'] - math.copysign(d, p['vx'])

    # 奔跑扬尘（冲刺时更密）
    if p['dust_cd'] > 0:
        p['dust_cd'] -= dt
    if p['on_ground'] and abs(p['vx']) > 85 and p['dust_cd'] <= 0:
        p['dust_cd'] = 0.07 if p['sprint'] else 0.13
        bx = p['x'] + p['w'] * 0.5 - math.copysign(p['w'] * 0.35, p['vx'])
        gs.particles.append(Particle(
            bx, p['y'] + p['h'] - 2,
            -p['vx'] * 0.15 + random.uniform(-18, 18),
            random.uniform(-55, -12),
            random.uniform(0.20, 0.40),
            random.choice([(196, 182, 152), (152, 142, 120), (112, 106, 92)]),
            random.uniform(2.5, 4.8) * (1.3 if p['sprint'] else 1.0), 130))

    # 跳跃缓冲 + 土狼时间 + 二段跳
    if INPUT['jump_pressed']:
        p['jump_buf'] = JUMP_BUFFER
    else:
        p['jump_buf'] = max(0.0, p['jump_buf'] - dt)
    if p['on_ground']:
        p['coyote'] = COYOTE_TIME
        p['jumps'] = 1
    else:
        p['coyote'] = max(0.0, p['coyote'] - dt)

    if p['jump_buf'] > 0:
        if p['coyote'] > 0:
            p['vy'] = JUMP_VY
            p['on_ground'] = False
            p['coyote'] = 0.0
            p['jump_buf'] = 0.0
            play(SND_JUMP)
            add_particles(p['x'] + p['w'] * 0.5, p['y'] + p['h'], 6,
                          (180, 170, 150), 90, 0.35, 3)
        elif p['jumps'] > 0:
            p['vy'] = DOUBLE_JUMP_VY
            p['jumps'] -= 1
            p['jump_buf'] = 0.0
            play(SND_JUMP)
            add_particles(p['x'] + p['w'] * 0.5, p['y'] + p['h'] * 0.6, 9,
                          (225, 210, 160), 130, 0.4, 3)

    p['vy'] = min(950.0, p['vy'] + GRAVITY * dt)
    was_air = not p['on_ground']
    landed = move_with_solids(p, dt, p['w'], p['h'])
    p['on_ground'] = landed
    if landed and was_air:
        play(SND_LAND)
    if landed and p['vy'] == 0 and _solid_at(p['x'] + p['w'] * 0.5, p['y'] + p['h'] + 2):
        p['safe_x'], p['safe_y'] = p['x'], p['y']

    # 掉坑处理
    if p['y'] > WIN_H_LIMIT:
        hurt_player(20)
        if gs.state == 'playing':
            p['x'], p['y'] = p['safe_x'], p['safe_y'] - 30
            p['vx'] = p['vy'] = 0.0
            show_toast('跌落战壕！-20 生命', 1.6)

    # 动画姿态
    if p['pose_t'] <= 0:
        if not p['on_ground']:
            p['pose'] = 'jump'
        elif abs(p['vx']) > 30:
            p['pose'] = 'run'
            p['anim_t'] += dt * (6 + abs(p['vx']) * 0.02)
        else:
            p['pose'] = 'idle'

    # 蓄力投掷
    if INPUT['throw_down']:
        gs.charging = True
        gs.charge = min(CHARGE_TIME, gs.charge + dt)
    if INPUT['throw_released'] and gs.charging:
        throw_explosive(gs.charge / CHARGE_TIME)
        gs.charging = False
        gs.charge = 0.0

    # 摄像机跟随（带前方预视）
    target = p['x'] - WIN_W * 0.36 + p['facing'] * CAM_LEAD * 0.4
    target = max(0.0, min(gs.level['width'] - WIN_W, target))
    gs.cam_x += (target - gs.cam_x) * min(1.0, CAM_SMOOTH * dt)


WIN_H_LIMIT = 760


# ============================ BOSS：汪警卫 ============================
def spawn_boss():
    """所有墓碑炸毁后，在地图尽头刷新最终 BOSS「汪警卫」。"""
    if gs.boss is not None:
        return gs.boss
    b = Boss(gs.level_index)
    gs.boss = b
    gs.boss_defeated = False
    gs.boss_death_t = 0.0
    play(SND_BOSS_SPAWN)
    play(SND_BARK)
    gs.shake_t = 0.55
    gs.shake_pow = 9.0
    add_particles(b.cx, b.cy, 42,
                  [(255, 110, 60), (255, 220, 100), (160, 50, 40)],
                  power=300, life=0.95, size=6)
    add_float_text(b.cx, b.y - 28, '汪警卫 登场！', (255, 130, 80))
    show_toast(f'墓碑已全部摧毁！最终 BOSS「{BOSS_NAME}」出现在地图尽头！', 4.2)
    return b


def _damage_boss(x, y, radius, damage):
    b = gs.boss
    if b is None or not b.alive:
        return
    d = math.hypot(b.cx - x, b.cy - y)
    if d > radius + 34:
        return
    falloff = max(0.55, 1.0 - d / (radius + 60) * 0.45)
    real = damage * falloff
    b.hp -= real
    b.hit_flash = 0.18
    b.phase = 'idle' if b.phase == 'charge' else b.phase
    add_float_text(b.cx, b.y - 12, f'-{int(real)}', (255, 195, 95))
    if b.hp <= 0:
        b.hp = 0
        b.alive = False
        b.laser = None
        gs.boss_defeated = True
        gs.boss_death_t = 1.35
        gs.score += BOSS_STATS['score'] + 500 + int(gs.player['hp']) * 5
        play(SND_EXPLODE)
        play(SND_LEVEL)
        gs.shake_t = 0.55
        gs.shake_pow = 11.0
        add_particles(b.cx, b.cy, 60,
                      [(255, 230, 110), (255, 140, 50), (220, 60, 40), (120, 90, 60)],
                      power=380, life=1.1, size=7)
        add_float_text(b.cx, b.cy - 40, f'{BOSS_NAME} 被击败！+{BOSS_STATS["score"]}',
                       (255, 230, 130))
        show_toast(f'BOSS「{BOSS_NAME}」已被击败！', 2.5)


def _dist_point_to_segment(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    ln2 = dx * dx + dy * dy
    if ln2 <= 1e-6:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / ln2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def update_boss(dt):
    b = gs.boss
    if b is None:
        return
    st = BOSS_STATS
    if not b.alive:
        if gs.boss_death_t > 0:
            gs.boss_death_t -= dt
            if gs.boss_death_t <= 0 and gs.state == 'playing':
                gs.state = 'win' if gs.level_index == len(LEVELS) - 1 else 'clear'
        return

    p = gs.player
    px, py = p['x'] + p['w'] * 0.5, p['y'] + p['h'] * 0.5
    b.anim_t += dt
    b.hit_flash = max(0.0, b.hit_flash - dt)
    b.attack_cd = max(0.0, b.attack_cd - dt)
    b.jump_cd -= dt
    b.timer -= dt
    b.facing = -1 if px < b.cx else 1

    ex, ey = b.eye_x, b.eye_y
    b.aim = math.atan2(py - ey, px - ex)
    arena_left = max(0.0, gs.level['width'] - 1300)
    arena_right = gs.level['width'] - 40
    move_dir = 0

    if b.phase == 'idle':
        b.charge_ratio = 0.0
        b.laser = None
        dist = abs(px - b.cx)
        if dist > 210:
            move_dir = -1 if px < b.cx else 1
        if b.cx < arena_left:
            move_dir = 1
        if b.cx > arena_right:
            move_dir = -1
        if b.timer <= 0:
            b.phase = 'charge'
            b.timer = st['laser_charge']
            b.vx *= 0.2
            play(SND_LASER_CHARGE)
            if random.random() < 0.6:
                play(SND_BARK)
    elif b.phase == 'charge':
        b.charge_ratio = 1.0 - max(0.0, b.timer) / st['laser_charge']
        if random.random() < 0.65:
            a = b.aim + random.uniform(-0.14, 0.14)
            gs.particles.append(Particle(
                ex + math.cos(a) * 12, ey + math.sin(a) * 12,
                math.cos(a) * 90, math.sin(a) * 90,
                0.22, (255, 90, 60), 2.4, 0))
        if b.timer <= 0:
            b.phase = 'fire'
            b.timer = st['laser_fire']
            b.charge_ratio = 1.0
            play(SND_LASER)
            gs.shake_t = 0.22
            gs.shake_pow = 4.5
    elif b.phase == 'fire':
        b.charge_ratio = 1.0
        ln = st['laser_len']
        x2 = ex + math.cos(b.aim) * ln
        y2 = ey + math.sin(b.aim) * ln
        b.laser = (ex, ey, x2, y2)
        if random.random() < 0.7:
            k = random.uniform(0.1, 1.0)
            gs.particles.append(Particle(
                ex + (x2 - ex) * k, ey + (y2 - ey) * k,
                random.uniform(-55, 55), random.uniform(-55, 55),
                0.18, random.choice([(255, 90, 60), (255, 220, 120)]), 2.5, 0))
        hit = _dist_point_to_segment(px, py, ex, ey, x2, y2)
        if hit < st['laser_width'] * 0.5 + 16:
            hurt_player(st['laser_dmg'], ex)
            add_particles(px, py, 10,
                          [(255, 230, 150), (255, 90, 50)],
                          power=160, life=0.35, size=3)
        if b.timer <= 0:
            b.phase = 'recover'
            b.timer = st['laser_recover']
            b.laser = None
            b.charge_ratio = 0.0
    else:  # recover
        b.charge_ratio = 0.0
        b.laser = None
        if b.timer <= 0:
            b.phase = 'idle'
            b.timer = st['laser_idle']

    # 跳跃移动：只在地图尽头区域内活动，仍受重力与平台碰撞
    target_vx = move_dir * st['speed']
    b.vx += (target_vx - b.vx) * min(1.0, 6.0 * dt)
    b.vy = min(900.0, b.vy + GRAVITY * dt)
    landed = move_with_solids(b, dt, b.w, b.h)
    b.on_ground = landed
    if landed and move_dir != 0 and b.jump_cd <= 0:
        b.vy = -370
        b.jump_cd = 0.85
        play(SND_JUMP)

    # 近身撞咬
    if b.attack_cd <= 0 and _rects_overlap(b.x, b.y, b.w, b.h, p['x'], p['y'], p['w'], p['h']):
        hurt_player(st['contact_dmg'], b.cx)
        play(SND_BARK)
        b.attack_cd = 1.0
    if b.y > WIN_H_LIMIT:
        b.x = min(arena_right, max(arena_left, gs.level['width'] - 280))
        b.y = 520 - b.h
        b.vx = b.vy = 0.0


def _damage_tombs(x, y, radius, damage):
    for t in gs.tombs:
        if not t.alive:
            continue
        d = math.hypot(t.cx - x, t.cy - y)
        if d <= radius + 18:
            falloff = max(0.55, 1.0 - d / (radius + 45) * 0.45)
            t.hp -= damage * falloff
            t.hit_flash = 0.18
            if t.hp <= 0:
                t.hp = 0
                t.alive = False
                gs.tombs_destroyed += 1
                gs.score += 800
                add_particles(t.cx, t.cy, 26,
                              [(150, 148, 144), (110, 106, 102), (70, 66, 64)],
                              power=260, life=0.9, size=6)
                play(SND_STONE)
                add_float_text(t.cx, t.cy - 35, '墓碑摧毁 +800', (255, 220, 120))
                remain = sum(1 for q in gs.tombs if q.alive)
                show_toast(f'墓碑摧毁！剩余 {remain} 座', 1.8)


def _damage_zombies(x, y, radius, damage, knock=260):
    for z in gs.zombies:
        if not z.alive:
            continue
        zx, zy = z.x + z.w * 0.5, z.y + z.h * 0.5
        d = math.hypot(zx - x, zy - y)
        if d <= radius + 12:
            falloff = max(0.5, 1.0 - d / (radius + 40) * 0.5)
            real_dmg = damage * falloff
            k = knock
            # 铁盾兵正面大幅减伤，重锤兵抗击退
            if z.kind == 'shielder' and (x - zx) * z.facing > 0:
                real_dmg *= 0.42
            if z.kind == 'brute':
                real_dmg *= 0.85
                k *= 0.35
            z.hp -= real_dmg
            z.hit_flash = 0.18
            z.vx = (260 if zx >= x else -260) * 0.3 + math.copysign(k * 0.6, zx - x + 1e-6)
            z.vy = -min(340, k)
            if z.hp <= 0:
                z.hp = 0
                z.alive = False
                z.death_t = 0.45
                gs.kills += 1
                gs.score += ZOMBIE_STATS[z.kind]['score']
                add_particles(zx, zy, 12,
                              [(164, 146, 102), (140, 40, 36), (70, 66, 58)],
                              power=180, life=0.6, size=4)
                if random.random() < 0.22:
                    kind = 'medkit' if random.random() < 0.35 else gs.weapon
                    gs.pickups.append(Pickup(zx, zy - 14, kind))


def explode(x, y, radius, damage, kind='tnt', big=True):
    play(SND_EXPLODE if big else SND_SMALL_EXPLODE)
    gs.shake_t = 0.32 if big else 0.18
    gs.shake_pow = 8.0 if big else 4.5
    colors = [(255, 220, 100), (255, 140, 50), (220, 70, 45), (90, 84, 78)]
    add_particles(x, y, 28 if big else 15, colors, power=320 if big else 210,
                  life=0.65, size=6)
    _damage_tombs(x, y, radius, damage)
    _damage_zombies(x, y, radius, damage, knock=300 if big else 200)
    _damage_boss(x, y, radius, damage)
    st = EXPLOSIVES[kind]
    if st['kind'] == 'fire':
        gs.fires.append(Fire(x, y, radius, st['fire_time'], st['damage']))
        play(SND_FIRE)
    gs.texts.append([x, y - 20, '轰！', (255, 215, 120), 0.55])


def _explosive_hits_solid(e):
    for (sx, sy, sw, sh) in gs.solids:
        if _rects_overlap(e.x - e.r, e.y - e.r, e.r * 2, e.r * 2, sx, sy, sw, sh):
            return sy
    return None


def update_explosives(dt):
    for e in list(gs.explosives):
        if not e.alive:
            gs.explosives.remove(e)
            continue
        e.spin += dt * 11
        e.vy = min(900.0, e.vy + GRAVITY * 0.82 * dt)
        nx = e.x + e.vx * dt
        ny = e.y + e.vy * dt

        # 碰到墙壁水平反弹
        if _solid_at(nx + math.copysign(e.r, e.vx), e.y):
            e.vx *= -0.45
        else:
            e.x = nx

        if _solid_at(e.x, ny + e.r):
            if not e.bounced and abs(e.vy) > 160:
                e.vy = -e.vy * 0.30
                e.vx *= 0.68
                e.bounced = True
                e.fuse = min(e.fuse, 0.28)
            else:
                e.y = ny - e.r
                e.vy = 0.0
                e.vx *= 0.82
        else:
            e.y = ny

        # 碰到墓碑：贴在碑面并快爆
        for t in gs.tombs:
            if not t.alive:
                continue
            tx, ty, tw, th = t.rect
            if _rects_overlap(e.x - e.r, e.y - e.r, e.r * 2, e.r * 2, tx, ty, tw, th):
                e.vx *= -0.25
                e.vy = 0.0
                e.fuse = min(e.fuse, 0.22)
                break

        # 集束炸药在飞行中分裂
        if e.behavior == 'cluster' and not e.is_child and not e.split and e.fuse < e.fuse_max * 0.55:
            e.split = True
            for off in (-1, 0, 1):
                gs.explosives.append(Explosive(
                    'grenade', e.x, e.y - 6,
                    e.vx * 0.45 + off * 105, -190 + off * 25,
                    radius=e.radius, damage=e.damage, is_child=True))
            add_particles(e.x, e.y, 10, [(198, 160, 92), (178, 46, 40)],
                          power=140, life=0.4, size=3)
            e.alive = False
            gs.explosives.remove(e)
            continue

        e.fuse -= dt
        if e.fuse <= 0 or e.y > WIN_H_LIMIT:
            e.alive = False
            if e.y <= WIN_H_LIMIT:
                if e.behavior == 'cluster':
                    for off in (-1, 0, 1):
                        gs.explosives.append(Explosive(
                            'grenade', e.x, e.y - 6,
                            e.vx * 0.5 + off * 110, -210,
                            radius=e.radius, damage=e.damage, is_child=True))
                    play(SND_SMALL_EXPLODE)
                else:
                    explode(e.x, e.y, e.radius, e.damage, e.kind, big=(e.radius >= 90))
            gs.explosives.remove(e)


def update_fires(dt):
    for f in list(gs.fires):
        f.life -= dt
        f.tick -= dt
        if f.tick <= 0:
            f.tick = 0.35
            dmg = f.dps * 0.35
            _damage_tombs(f.x, f.y, f.radius, dmg)
            _damage_zombies(f.x, f.y, f.radius, dmg, knock=30)
            _damage_boss(f.x, f.y, f.radius, dmg)
        if random.random() < 0.5:
            gs.particles.append(Particle(
                f.x + random.uniform(-f.radius * 0.6, f.radius * 0.6),
                f.y + random.uniform(-10, 6),
                random.uniform(-25, 25), random.uniform(-160, -70),
                random.uniform(0.25, 0.5),
                random.choice([(255, 220, 90), (255, 140, 50), (230, 80, 40)]),
                random.uniform(3, 6), -120))
        if f.life <= 0:
            gs.fires.remove(f)


def spawn_zombie(t):
    # 每个墓碑附近最多 3 个活着的日军小人
    nearby = sum(1 for z in gs.zombies
                 if z.alive and abs((z.x + z.w * 0.5) - t.cx) < 150)
    if nearby >= 3 or len(gs.zombies) >= MAX_ZOMBIES:
        return
    kind = random.choice(t.pool)
    side = -1 if t.cx > gs.player['x'] else 1
    zx = t.cx + side * 34
    z = Zombie(kind, zx, t.bottom)
    # 避免生成在墙里
    if _solid_at(z.x + z.w * 0.5, z.y + z.h * 0.5):
        return
    gs.zombies.append(z)
    play(SND_SPAWN)
    add_particles(zx, t.bottom - 20, 8, [(164, 146, 102), (96, 100, 96)],
                  power=90, life=0.5, size=3, gravity=120)


def update_tombs(dt):
    for t in gs.tombs:
        if not t.alive:
            continue
        if t.hit_flash > 0:
            t.hit_flash -= dt
        t.spawn_cd -= dt
        if t.spawn_cd <= 0:
            t.spawn_cd = t.interval * random.uniform(0.85, 1.15)
            if abs(t.cx - (gs.player['x'] + 15)) < 900:
                spawn_zombie(t)


def bomber_explode(z):
    zx, zy = z.x + z.w * 0.5, z.y + z.h * 0.5
    z.alive = False
    z.death_t = 0.0
    play(SND_EXPLODE)
    gs.shake_t = 0.28
    gs.shake_pow = 7.0
    add_particles(zx, zy, 26,
                  [(255, 220, 100), (255, 140, 50), (220, 70, 45), (90, 84, 78)],
                  power=260, life=0.6, size=5)
    gs.texts.append([zx, zy - 20, '轰！', (255, 190, 90), 0.6])
    p = gs.player
    px, py = p['x'] + p['w'] * 0.5, p['y'] + p['h'] * 0.5
    if math.hypot(px - zx, py - zy) < 112:
        hurt_player(z.dmg, zx)


def update_projectiles(dt):
    p = gs.player
    for pr in list(gs.projectiles):
        if not pr.alive:
            gs.projectiles.remove(pr)
            continue
        pr.life -= dt
        pr.spin += dt * 12
        pr.vy = min(900.0, pr.vy + GRAVITY * 0.75 * dt)
        pr.x += pr.vx * dt
        pr.y += pr.vy * dt
        if _solid_at(pr.x, pr.y) or pr.y > WIN_H_LIMIT or pr.life <= 0:
            add_particles(pr.x, pr.y, 6, [(190, 180, 150), (110, 100, 90)],
                          power=90, life=0.3, size=3)
            pr.alive = False
            gs.projectiles.remove(pr)
            continue
        if _rects_overlap(pr.x - pr.r, pr.y - pr.r, pr.r * 2, pr.r * 2,
                          p['x'], p['y'], p['w'], p['h']):
            hurt_player(pr.dmg, pr.x)
            add_particles(pr.x, pr.y, 8, [(190, 180, 150), (130, 40, 40)],
                          power=120, life=0.35, size=3)
            pr.alive = False
            gs.projectiles.remove(pr)


def update_zombies(dt):
    p = gs.player
    px = p['x'] + p['w'] * 0.5
    py = p['y'] + p['h'] * 0.5
    for z in list(gs.zombies):
        if z.hit_flash > 0:
            z.hit_flash -= dt
        if not z.alive:
            z.death_t -= dt
            z.y += 140 * dt
            if z.death_t <= 0:
                gs.zombies.remove(z)
            continue
        if z.attack_cd > 0:
            z.attack_cd -= dt
        if z.rally_t > 0:
            z.rally_t -= dt
        if z.ability_cd > 0:
            z.ability_cd -= dt
        if z.charge_t > 0:
            z.charge_t -= dt
        z.anim_t += dt * (4 + z.speed * 0.03)
        z.jump_cd -= dt

        zcx = z.x + z.w * 0.5
        dir_to = 1 if px > zcx else -1
        z.facing = dir_to
        spd = z.speed * (1.55 if z.rally_t > 0 else 1.0)

        # 兵种专属技能
        if z.kind == 'thrower':
            dist = abs(px - zcx)
            if 140 < dist < 460 and z.ability_cd <= 0:
                z.ability_cd = 2.5
                gs.projectiles.append(ZombieProjectile(
                    zcx, z.y + 12, dir_to * (270 + dist * 0.28),
                    -330 - dist * 0.14, z.dmg))
                play(SND_THROW)
            elif dist < 130:
                dir_to = -dir_to
                spd *= 0.75
        elif z.kind == 'bomber':
            if math.hypot(px - zcx, py - (z.y + z.h * 0.5)) < 56:
                bomber_explode(z)
                continue
            spd *= 1.0 + 0.15 * math.sin(gs.t * 16)
        elif z.kind == 'brute':
            if z.ability_cd <= 0 and abs(px - zcx) < 340:
                z.ability_cd = 3.2
                z.charge_t = 0.65
                play(SND_ZOMBIE)
            if z.charge_t > 0:
                spd *= 2.5
        elif z.kind == 'commander':
            if z.ability_cd <= 0:
                z.ability_cd = 5.0
                play(SND_SPAWN)
                add_float_text(zcx, z.y - 22, '号令！', (255, 210, 110))
                for q in gs.zombies:
                    if q.alive and abs(q.x - z.x) < 280:
                        q.rally_t = 2.2
                if len(gs.zombies) < MAX_ZOMBIES:
                    gs.zombies.append(Zombie('grunt', zcx + dir_to * 28, z.y + z.h))

        # 朝玩家移动（保持击退冲量）
        z.vx += (dir_to * spd - z.vx) * min(1.0, (9.0 if z.charge_t > 0 else 5.0) * dt)
        z.vy = min(900.0, z.vy + GRAVITY * dt)
        was_air = not z.on_ground
        landed = move_with_solids(z, dt, z.w, z.h)
        z.on_ground = landed
        if landed and was_air and z.kind == 'brute':
            gs.shake_t = 0.16
            gs.shake_pow = 4.0

        # 遇墙或坑边缘时跳跃（跑酷式追击）
        if z.on_ground and z.jump_cd <= 0:
            ahead = z.x + z.w * 0.5 + dir_to * (z.w * 0.6 + 6)
            wall = _solid_at(ahead, z.y + z.h * 0.55)
            gap = not _solid_at(ahead, z.y + z.h + 8)
            if z.kind == 'crawler':
                if gap:
                    z.vy = -330
                    z.jump_cd = 0.55
            elif wall or gap or (z.kind == 'runner' and random.random() < 0.02):
                z.vy = -470 if z.kind != 'brute' else -390
                z.jump_cd = random.uniform(0.7, 1.4)

        # 接触玩家造成伤害
        if _rects_overlap(z.x, z.y, z.w, z.h, p['x'], p['y'], p['w'], p['h']):
            if z.attack_cd <= 0:
                hurt_player(z.dmg, z.x + z.w * 0.5)
                play(SND_ZOMBIE)
                z.attack_cd = 0.9
                if z.kind == 'bomber':
                    bomber_explode(z)
                    continue

        if z.y > WIN_H_LIMIT:
            z.alive = False
            gs.zombies.remove(z)


def check_pickups():
    p = gs.player
    px, py = p['x'] + p['w'] * 0.5, p['y'] + p['h'] * 0.5
    for pk in list(gs.pickups):
        if pk.taken:
            gs.pickups.remove(pk)
            continue
        if math.hypot(pk.x - px, pk.y - py) < 34:
            pk.taken = True
            gs.pickups.remove(pk)
            play(SND_PICKUP)
            if pk.kind == 'medkit':
                p['hp'] = min(PLAYER_MAX_HP, p['hp'] + 25)
                add_float_text(pk.x, pk.y - 12, '+25 生命', (130, 240, 160))
                show_toast('拾取医疗包 +25 生命', 1.3)
            else:
                st = EXPLOSIVES[pk.kind]
                amt = max(3, st['ammo'] // 3)
                gs.ammo[pk.kind] += amt
                add_float_text(pk.x, pk.y - 12, f"{st['short']} +{amt}", (255, 220, 120))
                show_toast(f"补给：{st['name']} +{amt}", 1.3)


def update_particles(dt):
    for pt in list(gs.particles):
        pt.life -= dt
        pt.vy += pt.gravity * dt
        pt.x += pt.vx * dt
        pt.y += pt.vy * dt
        if pt.life <= 0:
            gs.particles.remove(pt)
    for tx in list(gs.texts):
        tx[1] -= 34 * dt
        tx[4] -= dt
        if tx[4] <= 0:
            gs.texts.remove(tx)
    if gs.shake_t > 0:
        gs.shake_t -= dt
    if gs.hurt_flash > 0:
        gs.hurt_flash -= dt
    if gs.toast_t > 0:
        gs.toast_t -= dt


def update(dt):
    if gs.state != 'playing':
        update_particles(dt)
        return

    if INPUT['switch']:
        switch_explosive(INPUT['switch'])
        INPUT['switch'] = None
    if INPUT['cycle']:
        cycle_explosive(INPUT['cycle'])
        INPUT['cycle'] = 0

    gs.t += dt
    gs.time_played += dt
    update_player(dt)
    update_explosives(dt)
    update_fires(dt)
    update_tombs(dt)
    update_zombies(dt)
    update_boss(dt)
    update_projectiles(dt)
    check_pickups()
    update_particles(dt)

    # 全部墓碑炸毁后，地图尽头刷新最终 BOSS「汪警卫」；击败 BOSS 才通关
    if (gs.state == 'playing' and gs.boss is None and not gs.boss_defeated
            and not any(t.alive for t in gs.tombs)):
        spawn_boss()
