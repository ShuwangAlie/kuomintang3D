"""主菜单、关卡选择、操作说明、结算覆盖层、彩带效果。"""
import pygame, math, random, os
import settings
from settings import (
    WIN_W, WIN_H, GAME_H, screen,
    FONT_XS, FONT_S, FONT_M, FONT_L, FONT_XL, FONT_BOSS,
)
from levels import LEVELS
from world import gs


# ============================ 菜单背景 / 动态效果 ============================
_menu_bg = None
def get_menu_bg():
    global _menu_bg
    if _menu_bg is None:
        _menu_bg = pygame.Surface((WIN_W, WIN_H))
        _menu_bg.fill((22, 16, 10))
        for y in range(0, WIN_H, 40):
            off = 40 if (y // 40) % 2 else 0
            for x in range(-40, WIN_W + 40, 80):
                bx = x + off
                c = 45 + random.randint(-10, 25)
                pygame.draw.rect(_menu_bg, (c, c - 6, c - 12), (bx + 2, y + 2, 76, 36))
                pygame.draw.line(_menu_bg, (min(255, c + 25), c, c - 20),
                                 (bx + 2, y + 2), (bx + 78, y + 2))
        ov = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 155))
        _menu_bg.blit(ov, (0, 0))
    return _menu_bg

MENU_EMBERS = [[random.uniform(0, WIN_W), random.uniform(0, WIN_H),
                random.uniform(10, 34), random.uniform(1.0, 3.0),
                random.uniform(0, math.tau)] for _ in range(72)]

def update_menu_fx(dt):
    for e in MENU_EMBERS:
        e[1] -= e[2] * dt
        e[0] += math.sin(e[4] + e[1] * 0.02) * 6 * dt
        if e[1] < -8:
            e[1] = WIN_H + random.uniform(0, 40)
            e[0] = random.uniform(0, WIN_W)

def draw_menu_embers():
    for e in MENU_EMBERS:
        x, y = int(e[0]), int(e[1])
        size = max(1, int(e[3]))
        col = (150, 90, 35)
        pygame.draw.circle(screen, (90, 55, 22), (x, y), size + 2)
        pygame.draw.circle(screen, col, (x, y), size)

def get_menu_rects(count=5):
    rects = []
    y_start = 258
    h = 48
    gap = 9
    for i in range(count):
        rects.append(pygame.Rect(WIN_W // 2 - 170, y_start + i * (h + gap), 340, h))
    return rects

def draw_menu(sel, items, app_time):
    screen.blit(get_menu_bg(), (0, 0))
    draw_menu_embers()

    pulse = 0.5 + 0.5 * math.sin(app_time * 2.2)
    glow = FONT_XL.render("国军 3D", True, (165, 110, 35))
    glow.set_alpha(int(55 + 65 * pulse))
    screen.blit(glow, glow.get_rect(center=(WIN_W // 2 + 2, 122)))
    t1 = FONT_XL.render("国军 3D", True, (60, 30, 10))
    t2 = FONT_XL.render("国军 3D", True, (242, 202, 92))
    screen.blit(t1, t1.get_rect(center=(WIN_W // 2 + 4, 124 + int(math.sin(app_time * 1.8) * 1.5))))
    screen.blit(t2, t2.get_rect(center=(WIN_W // 2, 120 + int(math.sin(app_time * 1.8) * 1.5))))

    sub = FONT_M.render("—— 德军总部 风格 · 八关战役 · 最终决战 ——", True, (200, 170, 100))
    screen.blit(sub, sub.get_rect(center=(WIN_W // 2, 202)))

    pygame.draw.line(screen, (150, 110, 50), (WIN_W // 2 - 260, 242), (WIN_W // 2 + 260, 242), 2)
    pygame.draw.line(screen, (90, 65, 30), (WIN_W // 2 - 210, 245), (WIN_W // 2 + 210, 245), 1)

    rects = get_menu_rects(len(items))
    for i, item in enumerate(items):
        rect = rects[i]
        if i == sel:
            off = int(math.sin(app_time * 5.0) * 2)
            r2 = rect.move(0, off)
            pygame.draw.rect(screen, (95, 65, 25), r2, border_radius=4)
            pygame.draw.rect(screen, (225, 180, 65), r2, 2, border_radius=4)
            color = (255, 238, 140)
            pygame.draw.polygon(screen, (255, 220, 100), [
                (r2.x + 18, r2.y + 17), (r2.x + 18, r2.y + 33), (r2.x + 31, r2.y + 25)])
        else:
            pygame.draw.rect(screen, (35, 30, 22), rect, border_radius=4)
            pygame.draw.rect(screen, (100, 80, 45), rect, 1, border_radius=4)
            color = (190, 180, 155)
        txt = FONT_L.render(item, True, color)
        screen.blit(txt, txt.get_rect(center=rect.center))

    hint = FONT_S.render("↑↓ 选择    回车 / 鼠标点击 确认    ESC 退出", True, (160, 150, 130))
    screen.blit(hint, hint.get_rect(center=(WIN_W // 2, WIN_H - 68)))

    if settings.MUSIC_TRACKS:
        if settings.MUSIC_MUTED:
            m = "音乐：已静音  [N]"
        else:
            m = "音乐：" + os.path.basename(settings.MUSIC_TRACKS[settings.MUSIC_INDEX]) + "  [N]"
    else:
        m = "未找到 mp3 文件（把音乐放在游戏目录即可循环播放）"
    ms = FONT_XS.render(m, True, (150, 140, 115))
    screen.blit(ms, (14, WIN_H - 26))

    ver = FONT_XS.render("v1.0  八关战役 · Boss Chiang kai shek · 关于页面", True, (95, 85, 68))
    screen.blit(ver, (WIN_W - ver.get_width() - 14, WIN_H - 26))

def get_level_cols():
    return 2 if len(LEVELS) > 4 else 1

def get_level_rects():
    rects = []
    if get_level_cols() == 1:
        y0 = 150
        for i in range(len(LEVELS)):
            rects.append(pygame.Rect(WIN_W // 2 - 370, y0 + i * 98, 740, 82))
    else:
        w, h = 424, 84
        gap_x, gap_y = 32, 12
        x0 = (WIN_W - (w * 2 + gap_x)) // 2
        y0 = 142
        for i in range(len(LEVELS)):
            row, col = divmod(i, 2)
            rects.append(pygame.Rect(x0 + col * (w + gap_x),
                                     y0 + row * (h + gap_y), w, h))
    return rects

def draw_level_select(sel):
    screen.blit(get_menu_bg(), (0, 0))
    draw_menu_embers()
    title = FONT_L.render("选择关卡", True, (240, 200, 90))
    screen.blit(title, title.get_rect(center=(WIN_W // 2, 62)))
    sub = FONT_S.render(f"所有关卡已解锁 · 共 {len(LEVELS)} 关，最终 Boss 位于最后一关", True, (185, 170, 145))
    screen.blit(sub, sub.get_rect(center=(WIN_W // 2, 104)))

    rects = get_level_rects()
    for i, lv in enumerate(LEVELS):
        rect = rects[i]
        compact = rect.w < 600
        selected = (i == sel)
        if selected:
            pygame.draw.rect(screen, (78, 55, 26), rect, border_radius=6)
            pygame.draw.rect(screen, (225, 180, 65), rect, 2, border_radius=6)
        else:
            pygame.draw.rect(screen, (30, 26, 20), rect, border_radius=6)
            pygame.draw.rect(screen, (95, 75, 45), rect, 1, border_radius=6)

        num = FONT_XS.render(f"第 {i + 1} 关", True, (200, 175, 110))
        screen.blit(num, (rect.x + 16, rect.y + 8))
        name_font = FONT_M if compact else FONT_L
        name = name_font.render(lv["name"], True, (255, 230, 150) if selected else (215, 205, 180))
        screen.blit(name, (rect.x + 16, rect.y + (24 if compact else 26)))
        brief = FONT_XS.render(lv["brief"], True, (190, 180, 160))
        screen.blit(brief, (rect.x + 16, rect.y + (56 if compact else 58)))

        count = len(lv.get("enemies", [])) + (1 if lv.get("boss") else 0)
        info = f"敌人 {count}"
        inf = FONT_XS.render(info, True, (155, 200, 160))
        screen.blit(inf, (rect.right - inf.get_width() - 16, rect.y + 10))
        tag = "最终 BOSS" if lv.get("boss") else "清除全部敌人"
        tg = FONT_XS.render(tag, True, (230, 120, 100) if lv.get("boss") else (150, 170, 150))
        screen.blit(tg, (rect.right - tg.get_width() - 16, rect.y + 56))

        if selected:
            pygame.draw.polygon(screen, (255, 220, 100), [
                (rect.right - 18, rect.centery - 12), (rect.right - 18, rect.centery + 12),
                (rect.right - 5, rect.centery)])

    hint = FONT_S.render("方向键 选择    回车 开始    ESC 返回", True, (160, 150, 130))
    screen.blit(hint, hint.get_rect(center=(WIN_W // 2, WIN_H - 40)))

def draw_help():
    screen.blit(get_menu_bg(), (0, 0))
    draw_menu_embers()
    title = FONT_XL.render("操作说明", True, (240, 200, 90))
    screen.blit(title, title.get_rect(center=(WIN_W // 2, 64)))

    lines = [
        ("WASD / 方向键     移动", (220, 220, 220)),
        ("Shift             冲刺（按住加速移动）", (190, 235, 255)),
        ("鼠标左右移动       转向视角", (220, 220, 220)),
        ("左键 / 空格        开火（冲锋枪可按住连发）", (220, 220, 220)),
        ("1 - 4 / 鼠标滚轮   切换武器", (160, 230, 255)),
        ("R                 换弹（阵亡时重试 / 通关后重开）", (255, 220, 140)),
        ("E                 开门 / 使用钥匙", (220, 220, 220)),
        ("M                 开关旋转小地图（前方始终朝上）", (200, 220, 255)),
        ("N                 开关背景音乐    - / = 调节音量", (200, 220, 255)),
        ("Enter             关卡完成后进入下一关", (200, 240, 200)),
        ("ESC               暂停游戏（暂停中可继续 / 重试 / 回主菜单）", (220, 220, 220)),
        ("", (0, 0, 0)),
        ("目标：清空每关敌人；最终关击败 Boss「Chiang Kai Shek」即可通关。", (240, 190, 110)),
        ("提示：士兵死亡会掉落补给或武器；弹匣打空自动换弹，按 R 也可手动换弹。", (190, 200, 160)),
    ]
    y = 136
    for text, color in lines:
        if text:
            s = FONT_M.render(text, True, color)
            screen.blit(s, s.get_rect(center=(WIN_W // 2, y)))
        y += 29

    back = FONT_S.render("按任意键 / 点击鼠标返回主菜单", True, (150, 150, 140))
    screen.blit(back, back.get_rect(center=(WIN_W // 2, WIN_H - 34)))

def draw_about():
    screen.blit(get_menu_bg(), (0, 0))
    draw_menu_embers()
    title = FONT_XL.render("关 于", True, (240, 200, 90))
    screen.blit(title, title.get_rect(center=(WIN_W // 2, 58)))

    panel = pygame.Rect(WIN_W // 2 - 370, 104, 740, 404)
    pygame.draw.rect(screen, (28, 24, 18), panel, border_radius=8)
    pygame.draw.rect(screen, (150, 118, 54), panel, 2, border_radius=8)
    pygame.draw.rect(screen, (78, 62, 34), panel.inflate(-8, -8), 1, border_radius=6)
    pygame.draw.line(screen, (90, 70, 38), (panel.x + 24, panel.y + 54),
                     (panel.right - 24, panel.y + 54), 1)

    name = FONT_L.render("国军 3D", True, (255, 226, 130))
    screen.blit(name, (panel.x + 28, panel.y + 6))
    ver = FONT_XS.render("1.0 普通版  ·  v2.1", True, (172, 162, 140))
    screen.blit(ver, (panel.right - ver.get_width() - 28, panel.y + 26))

    lines = [
        ("类型", "第一人称射击 · 光线投射（致敬《德军总部 3D》）"),
        ("引擎", "Python 3 + Pygame，无需任何外部图片素材"),
        ("制作者","B站 鼠王啊烈"),
        ("辅助","deepseek")
    ]
    y = panel.y + 74
    for label, text in lines:
        lab = FONT_S.render(label, True, (220, 186, 96))
        screen.blit(lab, (panel.x + 32, y))
        txt = FONT_S.render(text, True, (222, 216, 200))
        screen.blit(txt, (panel.x + 100, y))
        y += 36

    tip = FONT_XS.render("本作品为学习与娱乐用途的原创实现，与任何现实政治立场无关。",
                         True, (160, 152, 132))
    screen.blit(tip, tip.get_rect(center=(WIN_W // 2, panel.bottom - 28)))

    back = FONT_S.render("按任意键 / 点击鼠标返回主菜单", True, (150, 150, 140))
    screen.blit(back, back.get_rect(center=(WIN_W // 2, WIN_H - 34)))

# ============================ 结算 / 覆盖层 ============================
def format_time(sec):
    sec = int(max(0, sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"

def spawn_confetti():
    gs.confetti = []
    colors = [(255, 210, 80), (240, 90, 70), (100, 220, 150), (90, 160, 255),
              (255, 140, 200), (255, 255, 240)]
    for _ in range(110):
        gs.confetti.append([
            random.uniform(0, WIN_W), random.uniform(-WIN_H, 0),
            random.uniform(-60, 60), random.uniform(80, 220),
            random.choice(colors), random.uniform(3, 8), random.uniform(0, math.tau)
        ])

def update_confetti(dt):
    for c in gs.confetti:
        c[0] += c[2] * dt
        c[1] += c[3] * dt
        c[6] += dt * 6
        if c[1] > WIN_H + 10:
            c[1] = random.uniform(-120, -10)
            c[0] = random.uniform(0, WIN_W)

def draw_confetti():
    for c in gs.confetti:
        x, y = int(c[0]), int(c[1])
        s = int(c[5])
        if 0 <= y < WIN_H:
            pygame.draw.rect(screen, c[4], (x, y, s, max(2, s // 2)))

def draw_pause_overlay():
    ov = pygame.Surface((WIN_W, GAME_H), pygame.SRCALPHA)
    ov.fill((4, 6, 10, 195))
    screen.blit(ov, (0, 0))
    t = FONT_XL.render("暂 停", True, (255, 220, 140))
    screen.blit(t, t.get_rect(center=(WIN_W // 2, GAME_H // 2 - 86)))
    opts = [
        ("Enter / P", "继续战斗", (180, 255, 190)),
        ("R", "重试本关", (255, 220, 140)),
        ("ESC / Q", "返回主菜单", (235, 200, 200)),
    ]
    y = GAME_H // 2 - 10
    for key, text, col in opts:
        ks = FONT_S.render(key, True, (255, 235, 150))
        screen.blit(ks, (WIN_W // 2 - 158, y))
        screen.blit(FONT_M.render(text, True, col), (WIN_W // 2 - 22, y - 3))
        y += 48
    hint = FONT_XS.render("游戏已暂停，鼠标已释放", True, (160, 160, 150))
    screen.blit(hint, hint.get_rect(center=(WIN_W // 2, GAME_H - 38)))

def draw_dead_overlay():
    ov = pygame.Surface((WIN_W, GAME_H), pygame.SRCALPHA)
    ov.fill((55, 0, 0, 175))
    screen.blit(ov, (0, 0))
    t = FONT_XL.render("阵 亡", True, (255, 90, 90))
    screen.blit(t, t.get_rect(center=(WIN_W // 2, GAME_H // 2 - 60)))
    sub = FONT_M.render("阵地失守了。", True, (235, 215, 215))
    screen.blit(sub, sub.get_rect(center=(WIN_W // 2, GAME_H // 2 - 2)))
    t2 = FONT_M.render("按 R 重试本关    ESC 返回主菜单", True, (235, 235, 235))
    screen.blit(t2, t2.get_rect(center=(WIN_W // 2, GAME_H // 2 + 58)))

def draw_level_clear_overlay():
    ov = pygame.Surface((WIN_W, GAME_H), pygame.SRCALPHA)
    ov.fill((0, 36, 12, 175))
    screen.blit(ov, (0, 0))
    t = FONT_XL.render("阵地肃清", True, (130, 255, 155))
    screen.blit(t, t.get_rect(center=(WIN_W // 2, GAME_H // 2 - 86)))
    sub = FONT_M.render(f"{gs.level['name']} 已完成", True, (235, 235, 235))
    screen.blit(sub, sub.get_rect(center=(WIN_W // 2, GAME_H // 2 - 20)))
    nxt = gs.level_index + 1
    if nxt < len(LEVELS):
        n = FONT_M.render(f"下一关：{LEVELS[nxt]['name']}", True, (255, 220, 130))
        screen.blit(n, n.get_rect(center=(WIN_W // 2, GAME_H // 2 + 22)))
    stats = FONT_S.render(f"得分 {gs.score:06d}    击杀 {gs.kills}    用时 {format_time(gs.time_played)}",
                          True, (200, 220, 200))
    screen.blit(stats, stats.get_rect(center=(WIN_W // 2, GAME_H // 2 + 64)))
    t2 = FONT_M.render("按 Enter 进入下一关    ESC 返回主菜单", True, (235, 235, 235))
    screen.blit(t2, t2.get_rect(center=(WIN_W // 2, GAME_H // 2 + 112)))

def draw_win_overlay():
    ov = pygame.Surface((WIN_W, GAME_H), pygame.SRCALPHA)
    ov.fill((8, 4, 2, 190))
    screen.blit(ov, (0, 0))
    draw_confetti()
    t = FONT_XL.render("全 剧 终", True, (255, 220, 100))
    screen.blit(t, t.get_rect(center=(WIN_W // 2, GAME_H // 2 - 104)))
    sub = FONT_BOSS.render("Chiang Kai Shek 已被击败", True, (255, 170, 110))
    screen.blit(sub, sub.get_rect(center=(WIN_W // 2, GAME_H // 2 - 42)))
    s2 = FONT_M.render("总统府已被攻占，战斗结束了。", True, (225, 215, 195))
    screen.blit(s2, s2.get_rect(center=(WIN_W // 2, GAME_H // 2 - 4)))
    stats = FONT_M.render(f"最终得分 {gs.score:06d}    击杀 {gs.kills}    机密文件 {gs.treasures}",
                          True, (255, 225, 150))
    screen.blit(stats, stats.get_rect(center=(WIN_W // 2, GAME_H // 2 + 46)))
    tm = FONT_S.render(f"总用时 {format_time(gs.time_played)}", True, (205, 200, 180))
    screen.blit(tm, tm.get_rect(center=(WIN_W // 2, GAME_H // 2 + 82)))
    t2 = FONT_M.render("按 R 重新开始    ESC 返回主菜单", True, (235, 235, 235))
    screen.blit(t2, t2.get_rect(center=(WIN_W // 2, GAME_H // 2 + 132)))
