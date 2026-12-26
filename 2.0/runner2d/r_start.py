"""2.0 横板跑酷模式 —— DOOM 风格入口：关卡选择、输入事件与主循环。"""
import os, sys, warnings, math, random
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
warnings.filterwarnings('ignore', message='pkg_resources is deprecated as an API.*')

import pygame
import r_settings as cfg
from r_settings import (
    screen, clock, FONT_XS, FONT_S, FONT_M, FONT_L, FONT_XL,
    WIN_W, WIN_H, SND_MENU, play, play_music, toggle_music,
    MUSIC_END_EVENT, EXPLOSIVE_ORDER,
)
from r_levels import LEVELS, THEMES
from r_world import (
    gs, INPUT, start_game, retry_level, advance_level,
    cycle_explosive, update, show_toast,
)
from r_render import (
    draw_game, draw_pause_overlay, draw_dead_overlay,
    draw_clear_overlay, draw_win_overlay, tick_anim,
    DEBUG_BTN_RECT, ENG_BTN_RECT, PAUSE_BTN_RECTS, PAUSE_ITEMS,
)
from r_console import console

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)
import doom_ui as du


def get_level_rects():
    rects = []
    w, h = 230, 162
    gap = 32
    total = len(LEVELS) * w + (len(LEVELS) - 1) * gap
    x0 = (WIN_W - total) // 2
    for i in range(len(LEVELS)):
        rects.append(pygame.Rect(x0 + i * (w + gap), 210, w, h))
    return rects


def draw_level_select(sel, t, sel_anim, hover, dt):
    du.fire_background(screen, t, WIN_W, WIN_H,
                       base_top=(18, 10, 12), base_bot=(78, 20, 16))
    du.doom_title(screen, FONT_XL, 'SELECT LEVEL', WIN_W // 2, 76, t, scale=0.9)
    du.bevel_text(screen, FONT_S, '横板跑酷 · 投掷中国老式炸药包 · 炸毁日军墓碑 · 决战汪警卫',
                  (WIN_W // 2, 146), du.BONE, center=True)
    pygame.draw.line(screen, du.RED, (110, 170), (WIN_W - 110, 170), 2)

    rects = get_level_rects()
    for i, r in enumerate(rects):
        lv = LEVELS[i]
        th = THEMES[lv['theme']]
        enter = du.ease_out_back((t - 0.09 * i) / 0.55)
        prox = max(0.0, 1.0 - abs(sel_anim - i))
        pulse = 0.5 + 0.5 * math.sin(t * 5.0)
        lift = int((1 - enter) * 70 - 7 * prox - (3 if hover == i else 0))
        rr = r.move(0, lift)
        du.draw_metal_frame(screen, rr, active=(prox > 0.35), pulse=pulse)

        # 卡片内嵌主题缩略幕
        inner = pygame.Rect(rr.x + 12, rr.y + 12, rr.w - 24, 52)
        screen.fill(th['sky_top'], inner)
        for y in range(inner.h):
            k = y / inner.h
            c = tuple(int(th['sky_top'][j] + (th['sky_bottom'][j] - th['sky_top'][j]) * k)
                      for j in range(3))
            pygame.draw.line(screen, c, (inner.x, inner.y + y), (inner.right, inner.y + y))
        pygame.draw.rect(screen, th['ground_edge'],
                         (inner.x, inner.bottom - 10, inner.w, 10))
        # 缩略墓碑
        for k in range(min(3, len(lv['tombs']))):
            tx = inner.x + 30 + k * 62
            pygame.draw.rect(screen, (78, 76, 78), (tx, inner.bottom - 34, 18, 24))
            pygame.draw.ellipse(screen, (78, 76, 78), (tx, inner.bottom - 40, 18, 14))
        pygame.draw.rect(screen, (54, 40, 36), inner, 1)
        du.bevel_text(screen, FONT_XS, f"第 {i + 1} 关 · {th['name']}",
                      (rr.x + 14, rr.y + 74), du.GOLD if prox > 0.35 else du.BONE_DIM)
        du.bevel_text(screen, FONT_M, lv['name'], (rr.x + 14, rr.y + 96),
                      du.RED_BRIGHT if prox > 0.35 else du.BONE,
                      highlight=(255, 160, 120) if prox > 0.35 else None)
        du.bevel_text(screen, FONT_XS,
                      f"墓碑 {len(lv['tombs'])} 座   炸药包 {len(lv['unlocked'])} 种",
                      (rr.x + 14, rr.y + 126), du.BONE_DIM)
        if prox > 0.35:
            du.skull_cursor(screen, rr.x + rr.w - 28, rr.y + 68, t)

    # 底部金属状态条（DOOM 风格）
    bar_y = 410
    screen.blit(du.metal_surface(WIN_W, WIN_H - bar_y, 7, dark=True), (0, bar_y))
    pygame.draw.line(screen, du.RED, (0, bar_y), (WIN_W, bar_y), 2)
    help_lines = [
        'A/D 或 ←/→ 移动（Shift 冲刺）    W/↑/空格 跳跃（可二段跳）    按住左键 / J 蓄力，松开投掷老式炸药包',
        '1-4 或滚轮切换炸药包    R 重试本关    F1 / ~ 打开控制台    F2 / 右上角 ENG 切换英文输入    N 音乐    ESC 暂停',
        '通关条件：炸毁本关全部日军墓碑，再击败地图尽头的 BOSS「汪警卫」（激光眼小狗）；墓碑刷新 9 种日军小人',
    ]
    for i, line in enumerate(help_lines):
        a = int(255 * du.clamp01((t - 0.45 - 0.10 * i) / 0.4))
        du.bevel_text(screen, FONT_S, line, (WIN_W // 2, 440 + i * 36),
                      du.BONE if i == 0 else du.BONE_DIM, center=True, alpha=a)
    blink = 0.55 + 0.45 * math.sin(t * 5.5)
    col = tuple(int(du.GOLD[j] * blink + 60 * (1 - blink)) for j in range(3))
    du.bevel_text(screen, FONT_S, 'PRESS ENTER TO START  //  方向键 / 1-4 / 鼠标选关',
                  (WIN_W // 2, WIN_H - 32), col, center=True)


def _init_input_env():
    """进入游戏时切到英文输入并置前窗口；不独占鼠标与键盘。"""
    du.focus_window(force=True)
    du.force_english_input()


def main():
    _init_input_env()
    play_music(0)
    app_state = 'level_select'
    level_sel = 0
    sel_anim = 0.0
    pause_sel = 0
    mouse_pos = (0, 0)
    held = set()
    mouse_held = False
    running = True
    t = 0.0

    def pause_action(idx):
        nonlocal app_state, pause_sel
        if idx == 0:
            app_state = 'playing'
            reset_input()
        elif idx == 1:
            retry_level()
            reset_input()
            app_state = 'playing'
        elif idx == 2:
            console.toggle()
            reset_input()
            return
        elif idx == 3:
            app_state = 'level_select'
            reset_input()
        pause_sel = 0

    def reset_input():
        nonlocal mouse_held
        mouse_held = False
        gs.charging = False
        gs.charge = 0.0
        INPUT['jump_pressed'] = False
        INPUT['throw_down'] = INPUT['throw_released'] = False
        INPUT['switch'] = None
        INPUT['cycle'] = 0
        # 保留物理按住的方向键，防止按住移动键进入关卡时人物无法移动
        keys = pygame.key.get_pressed()
        INPUT['left'] = (pygame.K_a in held or pygame.K_LEFT in held
                         or bool(keys[pygame.K_a]) or bool(keys[pygame.K_LEFT]))
        INPUT['right'] = (pygame.K_d in held or pygame.K_RIGHT in held
                          or bool(keys[pygame.K_d]) or bool(keys[pygame.K_RIGHT]))
        INPUT['sprint'] = (pygame.K_LSHIFT in held or pygame.K_RSHIFT in held
                           or bool(keys[pygame.K_LSHIFT]) or bool(keys[pygame.K_RSHIFT]))

    hist_len = len(console.history)
    while running:
        dt = min(clock.tick(cfg.FPS) / 1000.0, 0.05)
        t += dt
        overlay_key = None
        if app_state == 'paused':
            overlay_key = 'pause'
        elif app_state in ('dead', 'clear', 'win'):
            overlay_key = app_state
        elif gs.state != 'playing':
            overlay_key = gs.state
        tick_anim(dt, overlay_key)
        INPUT['jump_pressed'] = False
        INPUT['throw_down'] = False
        INPUT['throw_released'] = False
        INPUT['switch'] = None
        INPUT['cycle'] = 0

        for ev in pygame.event.get():
            # 即使控制台消费事件，也要同步释放 held，否则关闭控制台后人物会自己一直跑
            if ev.type == pygame.KEYUP:
                held.discard(ev.key)
            prev_console_active = console.active
            if console.handle_event(ev):
                if console.active != prev_console_active:
                    reset_input()
                continue
            if ev.type == pygame.QUIT:
                running = False
                break
            if ev.type == getattr(pygame, 'WINDOWFOCUSLOST', -1):
                held.clear()
                reset_input()
                continue
            if ev.type == MUSIC_END_EVENT:
                play_music(cfg.MUSIC_INDEX + 1)
                continue
            if ev.type == pygame.MOUSEMOTION:
                mouse_pos = ev.pos
            if ev.type == pygame.MOUSEBUTTONDOWN and not pygame.key.get_focused():
                du.focus_window(force=True)

            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_F2:
                    du.force_english_input()
                    if gs.player:
                        show_toast('已切换至英文输入（ENG）', 1.6)
                    continue
                if ev.key == pygame.K_n:
                    toggle_music()
                    continue
                if ev.key not in held:
                    held.add(ev.key)
                    if app_state == 'level_select':
                        if ev.key == pygame.K_ESCAPE:
                            running = False
                        elif ev.key in (pygame.K_LEFT, pygame.K_a):
                            level_sel = (level_sel - 1) % len(LEVELS)
                            play(SND_MENU)
                        elif ev.key in (pygame.K_RIGHT, pygame.K_d):
                            level_sel = (level_sel + 1) % len(LEVELS)
                            play(SND_MENU)
                        elif ev.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                            level_sel = ev.key - pygame.K_1
                            play(SND_MENU)
                        elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                            start_game(level_sel)
                            reset_input()
                            app_state = 'playing'
                    elif app_state == 'playing':
                        if ev.key in (pygame.K_w, pygame.K_UP, pygame.K_SPACE):
                            INPUT['jump_pressed'] = True
                        elif ev.key == pygame.K_j:
                            INPUT['throw_down'] = True
                        elif ev.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                            idx = ev.key - pygame.K_1
                            if idx < len(EXPLOSIVE_ORDER):
                                INPUT['switch'] = EXPLOSIVE_ORDER[idx]
                        elif ev.key == pygame.K_r:
                            retry_level()
                            reset_input()
                        elif ev.key == pygame.K_ESCAPE:
                            app_state = 'paused'
                            reset_input()
                    elif app_state == 'paused':
                        if ev.key in (pygame.K_UP, pygame.K_w):
                            pause_sel = (pause_sel - 1) % len(PAUSE_ITEMS)
                            play(SND_MENU)
                        elif ev.key in (pygame.K_DOWN, pygame.K_s):
                            pause_sel = (pause_sel + 1) % len(PAUSE_ITEMS)
                            play(SND_MENU)
                        elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_p):
                            pause_action(pause_sel)
                        elif ev.key == pygame.K_ESCAPE:
                            pause_action(0)
                        elif ev.key == pygame.K_r:
                            pause_action(1)
                        elif ev.key == pygame.K_q:
                            pause_action(3)
                    elif app_state == 'dead':
                        if ev.key == pygame.K_r:
                            retry_level()
                            reset_input()
                            app_state = 'playing'
                        elif ev.key == pygame.K_ESCAPE:
                            app_state = 'level_select'
                            reset_input()
                    elif app_state == 'clear':
                        if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                            if advance_level():
                                reset_input()
                                app_state = 'playing'
                        elif ev.key == pygame.K_ESCAPE:
                            app_state = 'level_select'
                            reset_input()
                    elif app_state == 'win':
                        if ev.key == pygame.K_r:
                            start_game(0)
                            reset_input()
                            app_state = 'playing'
                        elif ev.key == pygame.K_ESCAPE:
                            app_state = 'level_select'
                            reset_input()

            elif ev.type == pygame.KEYUP:
                held.discard(ev.key)
                if app_state == 'playing' and ev.key == pygame.K_j:
                    INPUT['throw_released'] = True

            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if app_state == 'level_select':
                    for i, r in enumerate(get_level_rects()):
                        if r.collidepoint(ev.pos):
                            level_sel = i
                            start_game(i)
                            reset_input()
                            app_state = 'playing'
                            break
                elif app_state == 'playing':
                    if DEBUG_BTN_RECT.collidepoint(ev.pos):
                        console.toggle()
                        reset_input()
                        continue
                    if ENG_BTN_RECT.collidepoint(ev.pos):
                        du.force_english_input()
                        show_toast('已切换至英文输入（ENG）', 1.5)
                        continue
                    mouse_held = True
                elif app_state == 'paused':
                    if DEBUG_BTN_RECT.collidepoint(ev.pos):
                        console.toggle()
                        reset_input()
                        continue
                    if ENG_BTN_RECT.collidepoint(ev.pos):
                        du.force_english_input()
                        show_toast('已切换至英文输入（ENG）', 1.5)
                        continue
                    for i, r in enumerate(PAUSE_BTN_RECTS):
                        if r.collidepoint(ev.pos):
                            pause_sel = i
                            pause_action(i)
                            break
                    else:
                        pause_action(0)

            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
                if app_state == 'playing':
                    mouse_held = False
                    INPUT['throw_released'] = True

            elif ev.type == pygame.MOUSEWHEEL and app_state == 'playing':
                INPUT['cycle'] = 1 if ev.y < 0 else -1

        if not running:
            break

        # 控制台命令（如 level / hp 0）可能改变关卡或游戏状态，及时同步外层 app_state
        if len(console.history) != hist_len:
            hist_len = len(console.history)
            if gs.state == 'playing' and app_state in ('paused', 'dead', 'clear', 'win'):
                app_state = 'playing'
                pause_sel = 0
                reset_input()
            elif gs.state in ('dead', 'clear', 'win') and app_state in ('playing', 'paused'):
                app_state = gs.state
                pause_sel = 0
                reset_input()

        if app_state == 'playing' and not console.active:
            # 事件状态 + 实时按键状态双保险，防止窗口切换/丢事件导致人物不动
            keys = pygame.key.get_pressed()
            INPUT['left'] = (pygame.K_a in held or pygame.K_LEFT in held
                             or bool(keys[pygame.K_a]) or bool(keys[pygame.K_LEFT]))
            INPUT['right'] = (pygame.K_d in held or pygame.K_RIGHT in held
                              or bool(keys[pygame.K_d]) or bool(keys[pygame.K_RIGHT]))
            INPUT['sprint'] = (pygame.K_LSHIFT in held or pygame.K_RSHIFT in held
                               or bool(keys[pygame.K_LSHIFT]) or bool(keys[pygame.K_RSHIFT]))
            INPUT['throw_down'] = mouse_held or (pygame.K_j in held) or bool(keys[pygame.K_j])
            update(dt)
            if gs.state == 'dead':
                app_state = 'dead'
                reset_input()
            elif gs.state == 'clear':
                app_state = 'clear'
                reset_input()
            elif gs.state == 'win':
                app_state = 'win'
                reset_input()

        sel_anim += (level_sel - sel_anim) * min(1.0, 12.0 * dt)
        hover = -1
        if app_state == 'level_select':
            for i, r in enumerate(get_level_rects()):
                if r.collidepoint(mouse_pos):
                    hover = i
                    break
            draw_level_select(level_sel, t, sel_anim, hover, dt)
        else:
            draw_game(screen)
            if app_state == 'paused':
                draw_pause_overlay(screen, pause_sel)
            elif app_state == 'dead':
                draw_dead_overlay(screen)
            elif app_state == 'clear':
                draw_clear_overlay(screen)
            elif app_state == 'win':
                draw_win_overlay(screen)
        # 窗口未获得键盘焦点时给出轻量提示（不遮挡战斗画面与控制台）
        if not console.active and not pygame.key.get_focused():
            banner = pygame.Surface((420, 26), pygame.SRCALPHA)
            banner.fill((28, 14, 14, 215))
            pygame.draw.rect(banner, du.RED_BRIGHT, (0, 0, 420, 26), 2)
            du.bevel_text(banner, FONT_XS, '点击游戏窗口激活键盘控制 · F2 切换英文输入',
                          (210, 4), du.GOLD, center=True)
            banner_y = 138 if (gs.boss and gs.boss.alive) else 34
            screen.blit(banner, ((WIN_W - 420) // 2, banner_y))
        console.draw(screen, t)
        pygame.display.flip()

    try:
        pygame.mixer.music.stop()
    except Exception:
        pass
    if __name__ == '__main__':
        pygame.quit()
        sys.exit()


if __name__ == '__main__':
    du.safe_run(main, os.path.join(cfg.LOG_DIR, 'error.log'), '2D 横板跑酷')
