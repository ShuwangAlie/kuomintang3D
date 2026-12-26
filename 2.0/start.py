"""
国军 3D 2.0 —— DOOM 风格统一启动入口
模式一：3D 八关战役（1.0 普通版）
模式二：2D 横板跑酷（光头军人投掷老式炸药包，炸毁日军墓碑并击败 BOSS 汪警卫）
运行：python start.py
"""
import os, sys, subprocess, warnings, math, random, array
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
warnings.filterwarnings('ignore', message='pkg_resources is deprecated as an API.*')

try:
    import pygame
except ImportError:
    print('=' * 60)
    print('缺少 pygame 库，无法启动游戏。')
    print('当前 Python：', sys.executable, sys.version.split()[0])
    print('请执行：', sys.executable, '-m pip install pygame')
    print('或改用已安装 pygame 的 Python 解释器运行本文件。')
    print('=' * 60)
    try:
        input('按回车键关闭...')
    except Exception:
        pass
    raise SystemExit(1)

BASE_DIR = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else BASE_DIR
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
import doom_ui as du

WIN_W, WIN_H = 960, 620
MODES = [
    {
        'title': '3D 八关战役',
        'sub': '1.0 普通版 · 光线投射 FPS',
        'desc': '4 种枪械 · 钥匙门 · 最终 Boss',
        'dir': os.path.join(BASE_DIR, 'fps3d'),
        'script': 'start.py',
        'icon': 'fps',
    },
    {
        'title': '2D 横板跑酷',
        'sub': '新玩法 · 老式炸药包',
        'desc': '光头军人 · 日军小人 · 炸毁墓碑战汪警卫',
        'dir': os.path.join(BASE_DIR, 'runner2d'),
        'script': 'r_start.py',
        'icon': 'runner',
    },
]

pygame.init()
pygame.display.set_caption('国军 3D 2.0 —— DOOM 风格模式选择')
screen = pygame.display.set_mode((WIN_W, WIN_H))
clock = pygame.time.Clock()

_FONT_CANDIDATES = [
    r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\msyh.ttc',
    r'C:\Windows\Fonts\simhei.ttf', '/System/Library/Fonts/PingFang.ttc',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
]
def get_font(size, bold=True):
    for p in _FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                f = pygame.font.Font(p, size)
                f.set_bold(bold)
                return f
            except Exception:
                pass
    f = pygame.font.Font(None, size)
    f.set_bold(bold)
    return f

F_XS = get_font(15)
F_S = get_font(19)
F_M = get_font(27)
F_L = get_font(44)
F_XL = get_font(76, bold=True)

try:
    pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=256)
    AUDIO = True
except Exception:
    AUDIO = False


def _beep(f0=110, f1=70, dur=0.07, vol=0.14, noise=False):
    if not AUDIO:
        return None
    n = int(22050 * dur)
    buf = array.array('h')
    ph = 0.0
    for i in range(n):
        t = i / n
        ph += 2 * math.pi * (f0 + (f1 - f0) * t) / 22050
        v = (random.uniform(-1, 1) if noise else math.sin(ph)) * ((1 - t) ** 1.4) * vol
        s = int(v * 32767)
        buf.append(max(-32768, min(32767, s)))
        buf.append(max(-32768, min(32767, s)))
    try:
        return pygame.mixer.Sound(buffer=buf.tobytes())
    except Exception:
        return None


SND_MOVE = _beep(180, 120, 0.08, 0.16)
SND_ENTER = _beep(240, 90, 0.22, 0.22, noise=True)

LAST_ERROR = ''


def _focus_window(force=False):
    """温和置前窗口并切换到英文输入；不独占鼠标与键盘。"""
    du.focus_window(force=force)
    du.force_english_input()


def _draw_icon(screen, rect, kind, t):
    """卡片内嵌暗色屏幕中的 DOOM 风格像素剪影。"""
    x, y, w, h = rect.x + 20, rect.y + 52, rect.w - 40, 108
    screen.fill((16, 12, 12), (x, y, w, h))
    pygame.draw.rect(screen, (48, 36, 32), (x, y, w, h), 2)
    # 扫描线
    for sy in range(y + 2, y + h - 2, 4):
        pygame.draw.line(screen, (24, 16, 16), (x + 2, sy), (x + w - 2, sy))
    if kind == 'fps':
        # 城堡剪影 + 枪口
        for bx, bh in ((x + 40, 54), (x + 100, 74), (x + 164, 48), (x + 230, 66)):
            pygame.draw.rect(screen, (72, 46, 38), (bx, y + h - bh, 44, bh))
            for cx in range(bx + 8, bx + 40, 14):
                pygame.draw.rect(screen, (18, 12, 12), (cx, y + h - bh + 16, 7, 12))
        # 步枪剪影
        pygame.draw.rect(screen, (150, 140, 124), (x + 72, y + 70, 130, 9))
        pygame.draw.rect(screen, (96, 86, 74), (x + 90, y + 78, 24, 14))
        pygame.draw.rect(screen, (150, 140, 124), (x + 198, y + 66, 46, 5))
        flash = 0.5 + 0.5 * math.sin(t * 9)
        pygame.draw.circle(screen, (255, int(140 + 90 * flash), 50),
                           (x + 252, y + 68), int(5 + 9 * flash))
    else:
        # 墓碑 + 光头军人 + 老式炸药包
        pygame.draw.rect(screen, (86, 82, 80), (x + 176, y + 26, 46, 68), border_radius=3)
        pygame.draw.ellipse(screen, (86, 82, 80), (x + 176, y + 14, 46, 28))
        pygame.draw.line(screen, (40, 36, 36), (x + 199, y + 38), (x + 199, y + 76), 2)
        pygame.draw.line(screen, (40, 36, 36), (x + 186, y + 54), (x + 212, y + 54), 2)
        # 光头军人
        pygame.draw.ellipse(screen, (224, 184, 150), (x + 62, y + 34, 24, 24))
        pygame.draw.rect(screen, (74, 92, 60), (x + 58, y + 58, 32, 36))
        pygame.draw.line(screen, (40, 32, 28), (x + 78, y + 44), (x + 82, y + 44), 2)
        # 老式炸药包（土黄布 + 麻绳 + 红标 + 导火索）
        pygame.draw.rect(screen, (200, 160, 92), (x + 112, y + 62, 44, 30), border_radius=2)
        pygame.draw.rect(screen, (180, 44, 38), (x + 126, y + 68, 16, 18))
        pygame.draw.line(screen, (124, 94, 54), (x + 134, y + 62), (x + 134, y + 92), 3)
        pygame.draw.line(screen, (124, 94, 54), (x + 112, y + 77), (x + 156, y + 77), 3)
        pygame.draw.line(screen, (88, 72, 54), (x + 142, y + 62), (x + 156, y + 46), 2)
        pygame.draw.circle(screen, (255, 210, 90), (x + 156, y + 46), 3)


def draw_menu(sel, t, sel_anim, hover, dt):
    du.fire_background(screen, t, WIN_W, WIN_H)
    du.doom_title(screen, F_XL, '国军 3D  2.0', WIN_W // 2, 68, t)
    sub = 'DOOM STYLE  //  SELECT GAME MODE'
    du.bevel_text(screen, F_S, sub, (WIN_W // 2, 146), du.BONE_DIM, center=True)
    pygame.draw.line(screen, du.RED, (140, 166), (WIN_W - 140, 166), 2)

    rects = mode_rects()
    for i, r in enumerate(rects):
        m = MODES[i]
        enter = du.ease_out_back((t - 0.08 * i) / 0.55)
        prox = max(0.0, 1.0 - abs(sel_anim - i))
        pulse = 0.5 + 0.5 * math.sin(t * 5.0)
        lift = int((1 - enter) * 80 - 7 * prox - (3 if hover == i else 0))
        rr = r.move(0, lift)
        du.draw_metal_frame(screen, rr, active=(prox > 0.35), pulse=pulse)
        # 内嵌暗屏（模式剪影）
        _draw_icon(screen, rr, m['icon'], t)
        du.bevel_text(screen, F_L, m['title'], (rr.x + 24, rr.y + 166),
                      du.RED_BRIGHT if prox > 0.35 else du.BONE,
                      highlight=(255, 170, 130) if prox > 0.35 else None)
        du.bevel_text(screen, F_S, m['sub'], (rr.x + 24, rr.y + 216),
                      du.GOLD if prox > 0.35 else du.BONE_DIM)
        du.bevel_text(screen, F_XS, m['desc'], (rr.x + 24, rr.y + 246), du.BONE_DIM)
        if prox > 0.35:
            du.skull_cursor(screen, rr.x + rr.w - 34, rr.y + 16, t)
            du.bevel_text(screen, F_XS, 'MODE 01' if i == 0 else 'MODE 02 · NEW',
                          (rr.x + 24, rr.y + 16), du.GOLD)

    # 底部 DOOM 金属状态条
    bar = pygame.Rect(0, WIN_H - 66, WIN_W, 66)
    screen.blit(du.metal_surface(WIN_W, 66, 5, dark=True), (0, bar.y))
    pygame.draw.line(screen, du.RED, (0, bar.y), (WIN_W, bar.y), 2)
    blink = 0.55 + 0.45 * math.sin(t * 5.5)
    col = tuple(int(du.GOLD[j] * blink + 60 * (1 - blink)) for j in range(3))
    du.bevel_text(screen, F_M, 'PRESS ENTER TO LAUNCH',
                  (WIN_W // 2, WIN_H - 46), col, center=True)
    du.bevel_text(screen, F_XS, '←/→ 或 1-2 选模式    Enter 启动    F2 英文输入    ESC 退出',
                  (WIN_W // 2, WIN_H - 16), du.BONE_DIM, center=True)
    eng = 'ENG' if du.ENGlish_READY else 'IME?'
    du.bevel_text(screen, F_XS, eng, (WIN_W - 24 - F_XS.size(eng)[0], WIN_H - 16),
                  (150, 220, 150) if du.ENGlish_READY else du.RED_BRIGHT)
    if LAST_ERROR:
        du.bevel_text(screen, F_XS, '启动异常：' + LAST_ERROR[:80],
                      (WIN_W // 2, WIN_H - 84), du.RED_BRIGHT, center=True)
    pygame.display.flip()


def mode_rects():
    w, h, gap = 390, 272, 50
    x0 = (WIN_W - w * 2 - gap) // 2
    return [pygame.Rect(x0, 178, w, h), pygame.Rect(x0 + w + gap, 178, w, h)]


def _restore_hub():
    """从子模式返回后恢复主菜单窗口、音频与焦点。"""
    global screen
    try:
        pygame.event.clear()
        pygame.init()
        if AUDIO:
            try:
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=256)
            except Exception:
                pass
        # 3D 子模式会 pygame.quit()，必须重新绑定 screen，否则旧 Surface 已失效
        screen = pygame.display.set_mode((WIN_W, WIN_H))
        pygame.display.set_caption('国军 3D 2.0 —— DOOM 风格模式选择')
        _focus_window()
        screen.fill((0, 0, 0))
        pygame.display.flip()
    except Exception:
        pass


def _run_in_process(mode):
    """同进程运行子模式：打包 EXE 无外部脚本，也避免父子窗口焦点/按键丢失。"""
    import importlib
    d = mode['dir']
    if d not in sys.path:
        sys.path.insert(0, d)
    if mode['script'] == 'r_start.py':
        import r_start
        importlib.reload(r_start)
        pygame.event.clear()
        r_start.main()
        return
    # 3D 使用通用模块名（settings/world/render/ui/art/levels），返回后清理避免污染
    shared = ('settings', 'world', 'render', 'ui', 'art', 'levels', 'start')
    for name in shared:
        sys.modules.pop(name, None)
    old_path = list(sys.path)
    sys.path.insert(0, d)
    # 3D 退出时会调用 pygame.quit()；同进程中改为软退出，保留 display 供主菜单恢复
    orig_quit = pygame.quit

    def _soft_quit():
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass

    pygame.quit = _soft_quit
    try:
        mod = importlib.import_module('start')
        importlib.reload(mod)
        pygame.event.clear()
        mod.main()
    except SystemExit:
        pass
    finally:
        pygame.quit = orig_quit
        for name in shared:
            sys.modules.pop(name, None)
        sys.path[:] = old_path


def launch(mode):
    """启动模式。打包版与 2D 模式同进程运行；源码版 3D 仍用子进程隔离。"""
    global LAST_ERROR
    path = os.path.join(mode['dir'], mode['script'])
    if not os.path.exists(path):
        LAST_ERROR = '缺少模式文件 ' + os.path.basename(path)
        print(LAST_ERROR)
        return
    LAST_ERROR = ''
    if getattr(sys, 'frozen', False) or mode['script'] == 'r_start.py':
        try:
            _run_in_process(mode)
        except SystemExit:
            pass
        except Exception as e:
            import traceback
            traceback.print_exc()
            LAST_ERROR = str(e)[:100]
        finally:
            _restore_hub()
        return

    # 3D 模式为独立模块体系（settings/world/render/ui），用子进程隔离
    try:
        pygame.display.iconify()
    except Exception:
        pass
    try:
        env = os.environ.copy()
        env['PYTHONPATH'] = (mode['dir'] + os.pathsep + env['PYTHONPATH']
                             if env.get('PYTHONPATH') else mode['dir'])
        proc = subprocess.Popen([sys.executable, path], cwd=mode['dir'], env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, err = proc.communicate()
        if proc.returncode != 0:
            txt = (err or out).decode('utf-8', 'replace').strip().splitlines()
            LAST_ERROR = txt[-1][:100] if txt else f'退出码 {proc.returncode}'
            print('模式异常退出：', LAST_ERROR)
        else:
            LAST_ERROR = ''
    except Exception as e:
        LAST_ERROR = str(e)
        print('启动模式失败：', e)
    finally:
        _restore_hub()


def main():
    _focus_window()
    sel = 0
    sel_anim = 0.0
    hover = -1
    running = True
    t = 0.0
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        t += dt
        sel_anim += (sel - sel_anim) * min(1.0, 12.0 * dt)
        hover = -1
        for i, r in enumerate(mode_rects()):
            if r.collidepoint(pygame.mouse.get_pos()):
                hover = i
                break
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_F2:
                    du.force_english_input()
                    continue
                if ev.key in (pygame.K_LEFT, pygame.K_a, pygame.K_UP, pygame.K_w):
                    sel = (sel - 1) % len(MODES)
                    if SND_MOVE: SND_MOVE.play()
                elif ev.key in (pygame.K_RIGHT, pygame.K_d, pygame.K_DOWN, pygame.K_s):
                    sel = (sel + 1) % len(MODES)
                    if SND_MOVE: SND_MOVE.play()
                elif ev.key in (pygame.K_1, pygame.K_2):
                    sel = ev.key - pygame.K_1
                    if SND_MOVE: SND_MOVE.play()
                elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    if SND_ENTER: SND_ENTER.play()
                    launch(MODES[sel])
                elif ev.key == pygame.K_ESCAPE:
                    running = False
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                for i, r in enumerate(mode_rects()):
                    if r.collidepoint(ev.pos):
                        sel = i
                        if SND_ENTER: SND_ENTER.play()
                        launch(MODES[i])
                        break
        if running:
            draw_menu(sel, t, sel_anim, hover, dt)
    pygame.quit()
    sys.exit()


if __name__ == '__main__':
    du.safe_run(main, os.path.join(LOG_DIR, 'error.log'), '2.0 入口')
