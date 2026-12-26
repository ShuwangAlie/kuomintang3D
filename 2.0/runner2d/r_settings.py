"""
2.0 横板跑酷模式 —— 基础配置、字体、程序化音效与背景音乐
玩家：光头军人；武器：可投掷老式炸药包；敌人：日军小人；
目标：炸毁所有墓碑后，在地图尽头击败 BOSS「汪警卫」（发射激光眼的小狗）。
"""
import os, sys, math, random, array
import pygame

if getattr(sys, "frozen", False):
    _MEIPASS = getattr(sys, "_MEIPASS", None)
    _DATA_DIR = (os.path.join(_MEIPASS, "runner2d")
                 if _MEIPASS and os.path.isdir(os.path.join(_MEIPASS, "runner2d")) else None)
    BASE_DIR = _DATA_DIR or os.path.dirname(os.path.abspath(sys.executable))
    LOG_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    LOG_DIR = BASE_DIR

WIN_W, WIN_H = 1120, 640
GROUND_Y = 520
FPS = 60

# 玩家物理（跑酷手感：加速度 + 土狼时间 + 跳跃缓冲 + 二段跳 + Shift 冲刺）
GRAVITY = 1550.0
MOVE_SPEED = 300.0
MOVE_ACCEL = 3000.0
MOVE_FRICTION = 2200.0
SPRINT_MULT = 1.42
JUMP_VY = -585.0
DOUBLE_JUMP_VY = -530.0
COYOTE_TIME = 0.11
JUMP_BUFFER = 0.13
PLAYER_W, PLAYER_H = 30, 52
PLAYER_MAX_HP = 100
INVULN_TIME = 0.9

# 摄像机
CAM_LEAD = 150.0
CAM_SMOOTH = 7.0

# 中国老式炸药包参数（粗布包裹、麻绳捆扎、导火索引信）
EXPLOSIVES = {
    'tnt': {
        'name': '老式炸药包', 'short': '炸药包', 'ammo': 12, 'cooldown': 0.55,
        'fuse': 0.85, 'radius': 110, 'damage': 130, 'speed': 1.0,
        'color': (202, 162, 92), 'kind': 'fuse',
        'desc': '土黄粗布包 + 麻绳十字捆扎，抛物线投掷，落地延时起爆',
    },
    'grenade': {
        'name': '快爆小炸药包', 'short': '快爆包', 'ammo': 24, 'cooldown': 0.32,
        'fuse': 0.38, 'radius': 82, 'damage': 78, 'speed': 1.12,
        'color': (178, 142, 84), 'kind': 'fuse',
        'desc': '小号捆扎炸药包，短引信触地快爆，适合清理成群日军小人',
    },
    'molotov': {
        'name': '燃烧炸药包', 'short': '燃烧包', 'ammo': 10, 'cooldown': 0.75,
        'fuse': 0.18, 'radius': 78, 'damage': 30, 'fire_time': 3.6,
        'speed': 0.95, 'color': (220, 132, 62), 'kind': 'fire',
        'desc': '浸油布裹炸药包，炸开后留下持续火焰灼烧墓碑与日军',
    },
    'cluster': {
        'name': '集束炸药包', 'short': '集束包', 'ammo': 6, 'cooldown': 1.10,
        'fuse': 0.70, 'radius': 72, 'damage': 68, 'speed': 1.05,
        'color': (164, 124, 88), 'kind': 'cluster',
        'desc': '三包捆扎在一起，飞行中散开成 3 枚小炸药包覆盖大片区域',
    },
}
EXPLOSIVE_ORDER = ['tnt', 'grenade', 'molotov', 'cluster']

CHARGE_MIN = 240.0
CHARGE_MAX = 620.0
CHARGE_TIME = 0.75
THROW_VY = -390.0

# 日军小人兵种参数（9 种，全部佩戴军绿色作战帽）
ZOMBIE_STATS = {
    'grunt':     {'name': '日军步兵',   'hp': 45,  'speed': 60,  'dmg': 12, 'w': 28, 'h': 50, 'score': 100},
    'runner':    {'name': '日军突击兵', 'hp': 30,  'speed': 122, 'dmg': 9,  'w': 26, 'h': 46, 'score': 140},
    'heavy':     {'name': '日军机枪兵', 'hp': 115, 'speed': 38,  'dmg': 22, 'w': 36, 'h': 58, 'score': 260},
    'crawler':   {'name': '日军匍匐兵', 'hp': 35,  'speed': 158, 'dmg': 8,  'w': 28, 'h': 30, 'score': 130},
    'thrower':   {'name': '日军掷弹兵', 'hp': 65,  'speed': 52,  'dmg': 10, 'w': 28, 'h': 52, 'score': 200},
    'shielder':  {'name': '日军铁盾兵', 'hp': 160, 'speed': 42,  'dmg': 16, 'w': 32, 'h': 56, 'score': 280},
    'bomber':    {'name': '日军爆破兵', 'hp': 40,  'speed': 112, 'dmg': 28, 'w': 28, 'h': 48, 'score': 220},
    'brute':     {'name': '日军重锤兵', 'hp': 280, 'speed': 40,  'dmg': 30, 'w': 46, 'h': 74, 'score': 420},
    'commander': {'name': '日军军官',   'hp': 140, 'speed': 62,  'dmg': 15, 'w': 30, 'h': 56, 'score': 360},
}
ZOMBIE_ORDER = list(ZOMBIE_STATS.keys())

# 最终 BOSS：汪警卫（一只会发射激光眼的小狗，位于地图尽头）
BOSS_NAME = '汪警卫'
BOSS_STATS = {
    'name': '汪警卫',
    'title': 'BOSS · 汪警卫（激光眼小狗）',
    'hp_base': 520, 'hp_per_level': 150,
    'w': 74, 'h': 62, 'speed': 110,
    'contact_dmg': 18,
    'laser_charge': 0.80, 'laser_fire': 0.60, 'laser_recover': 0.55,
    'laser_idle': 1.25, 'laser_dmg': 20, 'laser_len': 1200, 'laser_width': 11,
    'score': 5000,
}

pygame.init()
pygame.display.set_caption("国军 3D 2.0 —— 横板跑酷：炸毁日军墓碑 · 决战汪警卫")
screen = pygame.display.set_mode((WIN_W, WIN_H))
clock = pygame.time.Clock()

try:
    pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=256)
    AUDIO = True
except Exception:
    AUDIO = False

_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\Deng.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
]
_fc = {}

def get_font(size, bold=False):
    key = (size, bold)
    if key in _fc:
        return _fc[key]
    f = None
    for path in _FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                f = pygame.font.Font(path, size)
                f.set_bold(bold)
                break
            except Exception:
                pass
    if f is None:
        f = pygame.font.Font(None, size)
        f.set_bold(bold)
    _fc[key] = f
    return f

FONT_XS = get_font(14)
FONT_S = get_font(18)
FONT_M = get_font(24)
FONT_L = get_font(40)
FONT_XL = get_font(68, bold=True)


def gen_sound(dur, kind, f0, f1, vol=0.3, sr=22050):
    """与 1.0 一致的程序化波形合成，无需外部音频文件。"""
    if not AUDIO:
        return None
    n = max(1, int(sr * dur))
    buf = array.array('h')
    phase = 0.0
    for i in range(n):
        t = i / n
        f = f0 + (f1 - f0) * t
        if kind == 'noise':
            v = random.uniform(-1, 1)
        else:
            phase += 2 * math.pi * f / sr
            if kind == 'sq':
                v = 1.0 if math.sin(phase) > 0 else -1.0
            elif kind == 'saw':
                v = 2.0 * (phase / (2 * math.pi) % 1.0) - 1.0
            else:
                v = math.sin(phase)
        env = (1.0 - t) ** 1.25
        s = int(v * env * vol * 32767)
        s = max(-32768, min(32767, s))
        buf.append(s)
        buf.append(s)
    try:
        return pygame.mixer.Sound(buffer=buf.tobytes())
    except Exception:
        return None


SND_THROW = gen_sound(0.12, 'noise', 1200, 380, 0.14)
SND_JUMP = gen_sound(0.11, 'sin', 280, 620, 0.14)
SND_LAND = gen_sound(0.07, 'noise', 220, 90, 0.10)
SND_EXPLODE = gen_sound(0.55, 'noise', 780, 55, 0.38)
SND_SMALL_EXPLODE = gen_sound(0.28, 'noise', 900, 120, 0.22)
SND_FIRE = gen_sound(0.35, 'noise', 460, 140, 0.18)
SND_STONE = gen_sound(0.40, 'noise', 520, 70, 0.30)
SND_HURT = gen_sound(0.22, 'sq', 190, 70, 0.28)
SND_PICKUP = gen_sound(0.16, 'sin', 680, 1420, 0.22)
SND_SPAWN = gen_sound(0.28, 'saw', 90, 210, 0.15)
SND_MENU = gen_sound(0.06, 'sin', 600, 920, 0.14)
SND_LEVEL = gen_sound(0.55, 'sin', 440, 980, 0.22)
SND_DIE = gen_sound(0.70, 'saw', 320, 55, 0.28)
SND_ZOMBIE = gen_sound(0.20, 'saw', 140, 80, 0.14)
SND_LASER = gen_sound(0.55, 'saw', 1480, 240, 0.24)
SND_LASER_CHARGE = gen_sound(0.60, 'sin', 240, 1380, 0.14)
SND_BARK = gen_sound(0.24, 'sq', 560, 180, 0.20)
SND_BOSS_SPAWN = gen_sound(0.95, 'saw', 90, 340, 0.26)


def play(s):
    if s:
        try:
            s.play()
        except Exception:
            pass


def find_music():
    if not AUDIO:
        return []
    tracks = []
    for d in (BASE_DIR, LOG_DIR):
        try:
            names = sorted((f for f in os.listdir(d)
                            if f.lower().endswith(('.mp3', '.ogg', '.wav'))),
                           key=lambda s: s.lower())
        except Exception:
            continue
        for n in names:
            p = os.path.join(d, n)
            if p not in tracks:
                tracks.append(p)
    return tracks


MUSIC_TRACKS = find_music()
MUSIC_INDEX = 0
MUSIC_VOLUME = 0.35
MUSIC_MUTED = False
MUSIC_END_EVENT = pygame.USEREVENT + 7


def play_music(index=0):
    global MUSIC_INDEX
    if not AUDIO or not MUSIC_TRACKS:
        return
    MUSIC_INDEX = index % len(MUSIC_TRACKS)
    try:
        pygame.mixer.music.load(MUSIC_TRACKS[MUSIC_INDEX])
        pygame.mixer.music.set_volume(0.0 if MUSIC_MUTED else MUSIC_VOLUME)
        pygame.mixer.music.play(-1 if len(MUSIC_TRACKS) == 1 else 0)
        pygame.mixer.music.set_endevent(MUSIC_END_EVENT)
    except Exception:
        pass


def toggle_music():
    global MUSIC_MUTED
    MUSIC_MUTED = not MUSIC_MUTED
    if AUDIO:
        try:
            pygame.mixer.music.set_volume(0.0 if MUSIC_MUTED else MUSIC_VOLUME)
        except Exception:
            pass
    return MUSIC_MUTED
