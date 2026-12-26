"""
国民党总部 3D —— 德军总部3D 风格复刻（多关卡 / 最终 Boss 版）
运行: pip install pygame && python start.py

操作:
    WASD / 方向键   移动
    Shift           冲刺（按住加速）
    鼠标左右移动     转向
    左键 / 空格      射击
    1 - 4 / 滚轮     切换武器
    R               换弹（阵亡时重试 / 通关后重开）
    E               开门 / 使用钥匙
    M               开关小地图
    N               开关背景音乐
    F1              输入调试
    Enter           关卡完成后进入下一关
    ESC             暂停（暂停中可继续 / 重试 / 回主菜单）
"""

import pygame, math, random, sys, os, array

# ============================ 基础配置 ============================
if getattr(sys, "frozen", False):
    _MEIPASS = getattr(sys, "_MEIPASS", None)
    _DATA_DIR = (os.path.join(_MEIPASS, "fps3d")
                 if _MEIPASS and os.path.isdir(os.path.join(_MEIPASS, "fps3d")) else None)
    BASE_DIR = _DATA_DIR or os.path.dirname(os.path.abspath(sys.executable))
    LOG_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    LOG_DIR = BASE_DIR
WIN_W, WIN_H = 960, 640
HUD_H = 100
GAME_H = WIN_H - HUD_H            # 540
SCALE = 2
W, H = WIN_W // SCALE, GAME_H // SCALE  # 480 x 270
HALF_H = H // 2
FOV = math.radians(66)
PLANE_LEN = math.tan(FOV / 2)
TEX = 64
DARK_STEPS = 12

pygame.init()
pygame.display.set_caption("国民党总部 3D —— 八关战役·最终决战")
screen = pygame.display.set_mode((WIN_W, WIN_H))
canvas = pygame.Surface((W, H))
clock = pygame.time.Clock()

try:
    pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=256)
    AUDIO = True
except Exception:
    AUDIO = False

# 全局：事件跟踪的按键状态（与 pygame.key.get_pressed 双保险）
held_keys = {}

# ============================ 字体 ============================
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
FONT_L = get_font(42)
FONT_XL = get_font(72, bold=True)
FONT_BOSS = get_font(30, bold=True)

# ============================ 音效 ============================
def gen_sound(dur, kind, f0, f1, vol=0.3, sr=22050):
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
        env = (1.0 - t) ** 1.2
        s = int(v * env * vol * 32767)
        s = max(-32768, min(32767, s))
        buf.append(s); buf.append(s)
    try:
        return pygame.mixer.Sound(buffer=buf.tobytes())
    except Exception:
        return None

SND_SHOOT = gen_sound(0.12, 'noise', 800, 200, 0.22)
SND_HURT = gen_sound(0.20, 'sq', 180, 80, 0.30)
SND_PICKUP = gen_sound(0.14, 'sin', 700, 1400, 0.22)
SND_DOOR = gen_sound(0.25, 'saw', 130, 80, 0.18)
SND_DIE = gen_sound(0.35, 'noise', 600, 100, 0.25)
SND_MENU = gen_sound(0.06, 'sin', 600, 900, 0.15)
SND_LOCKED = gen_sound(0.18, 'sq', 120, 90, 0.20)
SND_KEY = gen_sound(0.22, 'sin', 900, 1700, 0.18)
SND_ALERT = gen_sound(0.18, 'saw', 260, 180, 0.16)
SND_SUMMON = gen_sound(0.45, 'saw', 90, 240, 0.20)
SND_BOSS_SHOOT = gen_sound(0.22, 'saw', 320, 90, 0.22)
SND_BOSS_DIE = gen_sound(0.9, 'noise', 900, 40, 0.35)
SND_LEVEL = gen_sound(0.5, 'sin', 440, 880, 0.20)
SND_RELOAD = gen_sound(0.14, 'sq', 240, 140, 0.16)
SND_RELOAD_IN = gen_sound(0.12, 'sq', 180, 320, 0.16)
SND_RELOAD_DONE = gen_sound(0.10, 'sin', 720, 1080, 0.14)
SND_EMPTY = gen_sound(0.05, 'sq', 1150, 820, 0.10)
SND_SWITCH = gen_sound(0.07, 'sin', 520, 820, 0.13)
SND_SHOOT_PISTOL = gen_sound(0.10, 'noise', 950, 280, 0.20)
SND_SHOOT_SMG = gen_sound(0.07, 'noise', 1050, 420, 0.15)
SND_SHOOT_SHOTGUN = gen_sound(0.26, 'noise', 520, 70, 0.32)

# ============================ 武器 ============================
# mag: 弹匣容量, reload: 换弹秒数, cooldown: 射击间隔,
# dmg: 单发伤害范围, pellets: 弹丸数, spread: 散布(弧度),
# pickup: 弹药拾取量, range: 有效射程, recoil: 后坐力系数, auto: 按住连发
WEAPONS = {
    'pistol': {
        'name': '手枪', 'short': 'M1911', 'mag': 8, 'reload': 1.00,
        'cooldown': 0.30, 'dmg': (20, 28), 'pellets': 1, 'spread': 0.010,
        'pickup': 16, 'range': 18.0, 'recoil': 0.75, 'auto': False,
        'sound': SND_SHOOT_PISTOL,
    },
    'rifle': {
        'name': '步枪', 'short': 'M1 加兰德', 'mag': 12, 'reload': 1.25,
        'cooldown': 0.22, 'dmg': (24, 34), 'pellets': 1, 'spread': 0.003,
        'pickup': 20, 'range': 24.0, 'recoil': 1.00, 'auto': False,
        'sound': SND_SHOOT,
    },
    'smg': {
        'name': '冲锋枪', 'short': 'MP40', 'mag': 24, 'reload': 1.50,
        'cooldown': 0.085, 'dmg': (10, 15), 'pellets': 1, 'spread': 0.025,
        'pickup': 36, 'range': 18.0, 'recoil': 0.55, 'auto': True,
        'sound': SND_SHOOT_SMG,
    },
    'shotgun': {
        'name': '霰弹枪', 'short': 'M1897', 'mag': 6, 'reload': 1.90,
        'cooldown': 0.78, 'dmg': (9, 13), 'pellets': 8, 'spread': 0.085,
        'pickup': 10, 'range': 10.0, 'recoil': 1.50, 'auto': False,
        'sound': SND_SHOOT_SHOTGUN,
    },
}
WEAPON_ORDER = ['pistol', 'rifle', 'smg', 'shotgun']
DEFAULT_WEAPON = 'rifle'

def play(s):
    if s:
        s.play()

# ============================ 音乐 ============================
def find_music():
    if not AUDIO:
        return []
    tracks = []
    for d in (BASE_DIR, LOG_DIR):
        try:
            names = sorted((f for f in os.listdir(d)
                            if f.lower().endswith((".mp3", ".ogg", ".wav"))),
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
MUSIC_VOLUME = 0.45
MUSIC_MUTED = False
MUSIC_END_EVENT = pygame.USEREVENT + 1

def play_music(index=0):
    global MUSIC_INDEX
    if not AUDIO or not MUSIC_TRACKS:
        return
    MUSIC_INDEX = index % len(MUSIC_TRACKS)
    try:
        pygame.mixer.music.load(MUSIC_TRACKS[MUSIC_INDEX])
        pygame.mixer.music.set_volume(0.0 if MUSIC_MUTED else MUSIC_VOLUME)
        if len(MUSIC_TRACKS) == 1:
            pygame.mixer.music.play(-1)
        else:
            pygame.mixer.music.play()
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

def change_volume(delta):
    global MUSIC_VOLUME
    MUSIC_VOLUME = max(0.0, min(1.0, MUSIC_VOLUME + delta))
    if AUDIO and not MUSIC_MUTED:
        try:
            pygame.mixer.music.set_volume(MUSIC_VOLUME)
        except Exception:
            pass
    return MUSIC_VOLUME
