"""
DOOM (1993) 风格共享 UI 组件库 —— 金属拉丝面板、铆钉、浮雕巨字、火焰背景、光头军人状态脸。
全部由代码程序化生成，无外部图片资源。
"""
import os, sys, math, random, traceback
import pygame

# DOOM 经典配色
RED = (176, 30, 24)
RED_BRIGHT = (232, 62, 42)
RED_DARK = (96, 14, 12)
BONE = (226, 216, 192)
BONE_DIM = (152, 144, 128)
BRASS = (200, 156, 76)
GOLD = (244, 200, 96)
STONE = (68, 64, 60)
STONE_LIGHT = (116, 108, 96)
STONE_DARK = (28, 26, 24)
METAL_HI = (146, 138, 124)
METAL_LO = (38, 36, 34)
SCREEN_BG = (14, 12, 14)

_METAL_CACHE = {}
_FACE_CACHE = {}


def clamp01(x):
    return max(0.0, min(1.0, x))


def ease_out_back(x):
    x = clamp01(x)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


# ============================ 输入环境（Windows 英文输入 / 焦点） ============================
ENGlish_READY = False
WM_INPUTLANGCHANGEREQUEST = 0x0050
KLF_ACTIVATE = 0x00000001


def _win_hwnd():
    """取当前 pygame 窗口句柄。"""
    try:
        if pygame.display.get_init():
            return pygame.display.get_wm_info().get('window')
    except Exception:
        pass
    return None


def focus_window(force=False):
    """温和置前窗口，不模拟 Alt、不翻转 TOPMOST、不做鼠标独占。"""
    global ENGlish_READY
    if sys.platform != 'win32':
        return
    try:
        hwnd = _win_hwnd()
        if not hwnd:
            return
        import ctypes
        u = ctypes.windll.user32
        k = ctypes.windll.kernel32
        if not force and u.GetForegroundWindow() == hwnd:
            return
        cur_tid = k.GetCurrentThreadId()
        fg_tid = u.GetWindowThreadProcessId(u.GetForegroundWindow(), None)
        tgt_tid = u.GetWindowThreadProcessId(hwnd, None)
        attached = []
        for tid in (fg_tid, tgt_tid):
            if tid and tid != cur_tid and u.AttachThreadInput(cur_tid, tid, True):
                attached.append(tid)
        u.ShowWindow(hwnd, 9)  # SW_RESTORE
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
        for tid in attached:
            u.AttachThreadInput(cur_tid, tid, False)
    except Exception:
        pass


def force_english_input():
    """将游戏窗口切到英文输入法并关闭中文输入法组合，避免 WASD 被 IME 吞掉。

    同时执行：加载/激活 en-US 键盘布局、向窗口投递输入语言切换消息、
    关闭当前 IME 组合态、并将窗口的 IME 上下文解除关联。
    """
    global ENGlish_READY
    if sys.platform != 'win32':
        ENGlish_READY = True
        return True
    try:
        import ctypes
        u = ctypes.windll.user32
        imm = ctypes.windll.imm32

        u.LoadKeyboardLayoutW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint]
        u.LoadKeyboardLayoutW.restype = ctypes.c_void_p
        u.ActivateKeyboardLayout.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        u.ActivateKeyboardLayout.restype = ctypes.c_void_p
        u.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                   ctypes.c_void_p, ctypes.c_void_p]
        u.PostMessageW.restype = ctypes.c_int
        imm.ImmGetContext.argtypes = [ctypes.c_void_p]
        imm.ImmGetContext.restype = ctypes.c_void_p
        imm.ImmSetOpenStatus.argtypes = [ctypes.c_void_p, ctypes.c_int]
        imm.ImmSetOpenStatus.restype = ctypes.c_int
        imm.ImmAssociateContext.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        imm.ImmAssociateContext.restype = ctypes.c_void_p
        imm.ImmReleaseContext.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        imm.ImmReleaseContext.restype = ctypes.c_int

        hkl = u.LoadKeyboardLayoutW('00000409', KLF_ACTIVATE)
        if hkl:
            u.ActivateKeyboardLayout(hkl, 0)
        hwnd = _win_hwnd()
        if hwnd:
            if hkl:
                u.PostMessageW(hwnd, WM_INPUTLANGCHANGEREQUEST, 0, hkl)
            himc = imm.ImmGetContext(hwnd)
            if himc:
                imm.ImmSetOpenStatus(himc, 0)  # 关闭中文组合态
                imm.ImmReleaseContext(hwnd, himc)
            imm.ImmAssociateContext(hwnd, 0)  # 解除 IME 关联，WASD 直达 SDL
        ENGlish_READY = bool(hkl)
        return ENGlish_READY
    except Exception:
        ENGlish_READY = False
        return False


def metal_surface(w, h, seed=1, dark=False):
    """带竖向拉丝、斜面高光与四角铆钉的 DOOM 金属板（缓存）。"""
    key = (w, h, seed, dark)
    if key in _METAL_CACHE:
        return _METAL_CACHE[key]
    s = pygame.Surface((w, h))
    rng = random.Random(seed * 977 + w * 31 + h)
    base = (54, 50, 48) if dark else (74, 70, 66)
    for y in range(h):
        d = rng.randint(-5, 5) + int(4 * math.sin(y * 0.06))
        c = tuple(max(0, min(255, v + d)) for v in base)
        pygame.draw.line(s, c, (0, y), (w, y))
    for x in range(36, w, 72):
        seam = tuple(max(0, v - 16) for v in base)
        pygame.draw.line(s, seam, (x, 2), (x, h - 2), 1)
    # 内嵌斜面
    pygame.draw.line(s, METAL_HI, (1, 1), (w - 2, 1), 2)
    pygame.draw.line(s, METAL_HI, (1, 1), (1, h - 2), 2)
    pygame.draw.line(s, METAL_LO, (1, h - 2), (w - 2, h - 2), 2)
    pygame.draw.line(s, METAL_LO, (w - 2, 1), (w - 2, h - 2), 2)
    for rx, ry in ((7, 7), (w - 8, 7), (7, h - 8), (w - 8, h - 8)):
        pygame.draw.circle(s, (22, 20, 20), (rx, ry), 4)
        pygame.draw.circle(s, (128, 120, 108), (rx, ry), 3)
        pygame.draw.circle(s, (168, 158, 142), (rx - 1, ry - 1), 1)
    _METAL_CACHE[key] = s
    return s


def draw_metal_frame(screen, rect, active=False, pulse=0.0, radius=4, rivets=True):
    """DOOM 金属边框：拉丝底 + 斜面 + 铆钉；选中时红光脉冲。"""
    x, y, w, h = rect
    if active:
        glow = pygame.Surface((w + 16, h + 16), pygame.SRCALPHA)
        a = int(40 + 38 * pulse + 55 * pulse)
        pygame.draw.rect(glow, RED_BRIGHT + (min(160, a),),
                         (0, 0, w + 16, h + 16), 5, border_radius=radius + 4)
        screen.blit(glow, (x - 8, y - 8))
    screen.blit(metal_surface(w, h, 2, dark=not active), (x, y))
    bc = RED_BRIGHT if active else (108, 100, 90)
    pygame.draw.rect(screen, bc, rect, 3 if active else 1, border_radius=radius)
    if active:
        pygame.draw.rect(screen, (255, 160, 120, int(70 + 60 * pulse)),
                         rect.inflate(-6, -6), 1, border_radius=radius)
    elif rivets:
        for rx, ry in ((x + 7, y + 7), (x + w - 8, y + 7),
                       (x + 7, y + h - 8), (x + w - 8, y + h - 8)):
            pygame.draw.circle(screen, (22, 20, 20), (rx, ry), 4)
            pygame.draw.circle(screen, (128, 120, 108), (rx, ry), 3)


def bevel_text(screen, font, text, pos, color=BONE, shadow=(0, 0, 0),
               highlight=None, center=False, alpha=255):
    """DOOM 浮雕文字：黑色硬阴影 + 主色 + 顶部高光。"""
    s = font.render(text, True, color)
    if alpha < 255:
        s.set_alpha(alpha)
    if center:
        x, y = pos[0] - s.get_width() // 2, pos[1] - s.get_height() // 2
    else:
        x, y = pos
    sh = font.render(text, True, shadow)
    sh.set_alpha(min(255, int(alpha * 0.9)))
    screen.blit(sh, (x + 2, y + 2))
    if highlight:
        hi = font.render(text, True, highlight)
        hi.set_alpha(min(255, int(alpha * 0.55)))
        screen.blit(hi, (x, y - 1))
    screen.blit(s, (x, y))
    return s.get_rect(topleft=(x, y))


def doom_title(screen, font, text, center_x, center_y, t, scale=1.0):
    """DOOM 招牌巨型血红渐变浮雕字 + 金属底衬。"""
    s = font.render(text, True, (255, 255, 255))
    w, h = s.get_size()
    w, h = int(w * scale), int(h * scale)
    if scale != 1.0:
        s = pygame.transform.smoothscale(s, (w, h))
    x, y = int(center_x - w // 2), int(center_y - h // 2)
    # 金属板底衬 + 铆钉
    plate = pygame.Surface((w + 46, h + 24), pygame.SRCALPHA)
    plate.fill((20, 16, 16, 225))
    pygame.draw.rect(plate, STONE_LIGHT, (0, 0, w + 46, h + 24), 2)
    pygame.draw.rect(plate, RED_DARK, (3, 3, w + 40, h + 18), 1)
    screen.blit(plate, (x - 23, y - 12))
    # 垂直渐变：亮橙红 -> 血红 -> 暗红
    grad = pygame.Surface((w, h), pygame.SRCALPHA)
    for row in range(h):
        k = row / max(1, h - 1)
        pulse = 0.5 + 0.5 * math.sin(t * 3.2 + k * 3.0)
        r = max(0, min(255, int(248 - 66 * k + 12 * pulse)))
        g = max(0, min(255, int(112 - 86 * k + 20 * pulse * (1 - k))))
        b = max(0, min(255, int(48 - 36 * k)))
        grad.fill((r, g, b, 255), (0, row, w, 1))
    grad.blit(s, (0, 0), None, pygame.BLEND_RGBA_MULT)
    # 黑色硬阴影 + 暗红描边
    edge = pygame.Surface((w, h), pygame.SRCALPHA)
    edge.fill((10, 6, 6, 255))
    edge.blit(s, (0, 0), None, pygame.BLEND_RGBA_MULT)
    screen.blit(edge, (x + 5, y + 5))
    outline = pygame.Surface((w, h), pygame.SRCALPHA)
    outline.fill((72, 22, 16, 255))
    outline.blit(s, (0, 0), None, pygame.BLEND_RGBA_MULT)
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1)):
        screen.blit(outline, (x + dx, y + dy))
    screen.blit(grad, (x, y))
    # 铆钉
    for px, py in ((x - 16, y - 5), (x + w + 16, y - 5),
                   (x - 16, y + h + 5), (x + w + 16, y + h + 5)):
        pygame.draw.circle(screen, (168, 158, 142), (px, py), 3)
        pygame.draw.circle(screen, (32, 28, 26), (px, py), 1)


def skull_cursor(screen, x, y, t, size=18):
    """DOOM 风格红色小骷髅/箭头光标（弹跳）。"""
    yy = int(y + math.sin(t * 7.0) * 3)
    pygame.draw.polygon(screen, (24, 8, 8),
                        [(x + 2, yy), (x + size, yy + size // 2), (x + 2, yy + size)])
    pygame.draw.polygon(screen, RED_BRIGHT,
                        [(x, yy), (x + size - 2, yy + size // 2), (x, yy + size)])
    pygame.draw.circle(screen, (18, 8, 8), (x + size // 3, yy + size // 2), 2)
    pygame.draw.circle(screen, (18, 8, 8), (x + size // 3 + 6, yy + size // 2), 2)


def fire_background(screen, t, w, h, base_top=(14, 10, 12), base_bot=(84, 20, 14)):
    """DOOM 标题画面的地狱火焰背景（缓存渐变 + 动态火舌与火星）。"""
    key = (w, h, base_top, base_bot)
    if key not in _METAL_CACHE:
        bg = pygame.Surface((w, h))
        for y in range(h):
            k = y / max(1, h - 1)
            c = tuple(int(base_top[i] + (base_bot[i] - base_top[i]) * (k ** 1.6))
                      for i in range(3))
            pygame.draw.line(bg, c, (0, y), (w, y))
        # 远景石块/砖墙剪影
        rng = random.Random('doom-fire')
        for _ in range(70):
            bx, by = rng.randrange(0, w), rng.randrange(h // 2, h)
            bw, bh = rng.randint(24, 90), rng.randint(12, 34)
            pygame.draw.rect(bg, (rng.randint(22, 38), rng.randint(14, 22), rng.randint(14, 20)),
                             (bx, by, bw, bh))
        _METAL_CACHE[key] = bg
    screen.blit(_METAL_CACHE[key], (0, 0))
    # 底部摇曳火舌
    for i in range(0, w + 40, 38):
        ph = i * 0.037
        hh = 70 + 38 * math.sin(t * 3.8 + ph) + 22 * math.sin(t * 7.1 + ph * 2)
        hh = max(25, hh)
        pts = [(i - 20, h), (i, h - hh), (i + 20, h)]
        pygame.draw.polygon(screen, (150, 36, 18), pts)
        pygame.draw.polygon(screen, (222, 92, 28),
                            [(i - 12, h), (i + 2, h - hh * 0.68), (i + 13, h)])
        pygame.draw.polygon(screen, (250, 186, 62),
                            [(i - 6, h), (i + 2, h - hh * 0.38), (i + 7, h)])
    # 上升火星
    rng = random.Random(int(t * 12))
    for _ in range(26):
        sx = rng.randrange(0, w)
        sy = h - int((t * 90 + rng.randrange(0, 420)) % (h * 0.85))
        pygame.draw.circle(screen, rng.choice([(255, 210, 100), (255, 130, 50), (220, 60, 30)]),
                           (sx, sy), rng.choice([1, 2, 2]))


def doom_face(hp_ratio, hurt=False, dead=False, facing=1, t=0.0):
    """DOOM 风格光头军人状态脸（48×48）：正常 / 受伤 / 暴怒 / 阵亡。"""
    if dead:
        mood = 'dead'
    elif hp_ratio < 0.35:
        mood = 'angry'
    elif hurt or hp_ratio < 0.7:
        mood = 'hurt'
    else:
        mood = 'normal'
    key = (mood, facing, int(t * 3) % 2 if mood == 'normal' else 0)
    if key in _FACE_CACHE:
        return _FACE_CACHE[key]
    s = pygame.Surface((48, 48))
    s.blit(metal_surface(48, 48, 9, dark=True), (0, 0))
    skin = (226, 186, 152) if mood != 'angry' else (232, 164, 134)
    if mood == 'dead':
        skin = (148, 142, 128)
    # 军装领口
    pygame.draw.polygon(s, (74, 92, 60), [(4, 48), (14, 38), (34, 38), (44, 48)])
    pygame.draw.line(s, (40, 52, 34), (14, 38), (24, 46), 2)
    pygame.draw.line(s, (40, 52, 34), (34, 38), (24, 46), 2)
    # 光头
    pygame.draw.ellipse(s, (22, 18, 16), (9, 3, 31, 37))
    pygame.draw.ellipse(s, skin, (11, 5, 27, 33))
    pygame.draw.arc(s, (172, 130, 102), (12, 6, 25, 14), math.pi, math.tau, 1)
    # 耳朵
    pygame.draw.ellipse(s, skin, (8, 18, 5, 8))
    pygame.draw.ellipse(s, skin, (36, 18, 5, 8))
    off = 2 * facing
    # 眉眼
    if mood == 'dead':
        for ex in (16, 28):
            pygame.draw.line(s, (30, 24, 22), (ex - 3, 17), (ex + 3, 23), 2)
            pygame.draw.line(s, (30, 24, 22), (ex + 3, 17), (ex - 3, 23), 2)
    else:
        pygame.draw.rect(s, (48, 36, 28), (14 + off, 16, 8, 3))
        pygame.draw.rect(s, (48, 36, 28), (27 + off, 16, 8, 3))
        eh = 2 if mood == 'hurt' else 4
        for ex in (16, 29):
            pygame.draw.rect(s, (240, 236, 220), (ex + off, 20, 6, eh))
            pygame.draw.rect(s, (40, 30, 26) if mood != 'angry' else (170, 24, 20),
                             (ex + off + (2 if facing > 0 else 0), 20, 3, eh))
    # 鼻
    pygame.draw.line(s, (158, 114, 88), (24 + off, 21), (23 + off, 28), 2)
    # 嘴
    if mood == 'dead':
        pygame.draw.arc(s, (70, 34, 30), (17, 30, 14, 7), 0, math.pi, 2)
    elif mood == 'angry':
        pygame.draw.rect(s, (78, 28, 24), (16, 30, 16, 6))
        for tx in range(18, 32, 4):
            pygame.draw.line(s, (238, 230, 210), (tx, 30), (tx, 35), 1)
    elif mood == 'hurt':
        pygame.draw.arc(s, (92, 38, 32), (17, 29, 14, 8), math.pi, math.tau, 2)
        pygame.draw.line(s, (150, 36, 32), (14, 13), (18, 24), 2)
    else:
        pygame.draw.line(s, (112, 70, 56), (18, 32), (30, 32), 2)
    _FACE_CACHE[key] = s
    return s


def safe_run(main_fn, log_path, title='Game'):
    """异常兜底：写日志并显示 DOOM 风格错误面板，防止窗口一闪而过。"""
    try:
        main_fn()
    except SystemExit:
        raise
    except Exception:
        err = traceback.format_exc()
        try:
            with open(log_path, 'w', encoding='utf-8') as f:
                f.write(err)
        except Exception:
            pass
        print(f'[{title}] 运行出错，详情见 {log_path}\n{err}', file=sys.stderr)
        try:
            if not pygame.get_init():
                pygame.init()
            screen = pygame.display.set_mode((640, 340))
            pygame.display.set_caption(f'{title} - 错误')
            font = pygame.font.Font(r'C:\Windows\Fonts\msyh.ttc', 22)
            screen.fill((24, 12, 12))
            bevel_text(screen, font, '程序遇到错误（已记录到 error.log）', (320, 60),
                       RED_BRIGHT, center=True)
            lines = err.strip().splitlines()[-7:]
            for i, line in enumerate(lines):
                t = pygame.font.Font(r'C:\Windows\Fonts\consola.ttf', 14).render(
                    line[:90], True, BONE)
                screen.blit(t, (24, 110 + i * 24))
            bevel_text(screen, font, '按任意键或关闭窗口退出', (320, 300),
                       BONE_DIM, center=True)
            pygame.display.flip()
            clock = pygame.time.Clock()
            waiting = True
            while waiting:
                for ev in pygame.event.get():
                    if ev.type in (pygame.QUIT, pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                        waiting = False
                clock.tick(30)
        except Exception:
            pass
        raise SystemExit(1)
