"""入口：主循环、输入事件、菜单/关卡流程。"""
import os, warnings

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
warnings.filterwarnings("ignore", message="pkg_resources is deprecated as an API.*")

import pygame, sys
import settings
import world
import render
import ui
from settings import screen, clock, held_keys, SND_MENU, SND_LEVEL, play
from levels import LEVELS
from world import (
    gs, start_game, retry_level, advance_level, shoot, try_open_door,
    reload_weapon, switch_weapon, cycle_weapon, update_player,
    update_enemies, update_projectiles, check_pickup,
    update_particles, show_toast,
)
from render import draw_game, update_feedback
from ui import (
    draw_menu, draw_help, draw_level_select, draw_about,
    draw_dead_overlay, draw_level_clear_overlay, draw_win_overlay,
    draw_pause_overlay,
    update_menu_fx, spawn_confetti, update_confetti,
    get_menu_rects, get_level_rects, get_level_cols,
)


# ============================ 主循环 ============================
def main():
    global held_keys
    pygame.mouse.set_visible(True)
    pygame.event.set_grab(False)
    settings.play_music(0)

    app_state = "menu"
    menu_sel = 0
    level_sel = 0
    menu_items = ["开始游戏", "选择关卡", "操作说明", "关于", "退出游戏"]
    app_time = 0.0
    running = True

    def enter_menu():
        nonlocal app_state
        app_state = "menu"
        held_keys.clear()
        pygame.mouse.set_visible(True)
        pygame.event.set_grab(False)
        try:
            pygame.key.start_text_input()
        except Exception:
            pass

    def release_mouse():
        pygame.mouse.set_visible(True)
        pygame.event.set_grab(False)
        held_keys.clear()

    def resume_mouse():
        pygame.mouse.set_visible(False)
        pygame.event.set_grab(True)
        try:
            pygame.key.stop_text_input()
        except Exception:
            pass
        pygame.mouse.get_rel()

    def activate_menu(i):
        nonlocal app_state, level_sel, running
        if i == 0:
            start_game(0)
            app_state = "playing"
        elif i == 1:
            level_sel = 0
            app_state = "level_select"
        elif i == 2:
            app_state = "help"
        elif i == 3:
            app_state = "about"
        else:
            running = False

    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        app_time += dt

        # ---------- 事件 ----------
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
                break

            if ev.type == pygame.KEYDOWN:
                held_keys[ev.key] = True
            elif ev.type == pygame.KEYUP:
                held_keys[ev.key] = False
            elif ev.type == pygame.WINDOWFOCUSLOST:
                held_keys.clear()
                pygame.mouse.get_rel()
            elif ev.type == pygame.WINDOWFOCUSGAINED:
                pygame.mouse.get_rel()

            if ev.type == settings.MUSIC_END_EVENT:
                settings.play_music(settings.MUSIC_INDEX + 1)
                continue

            # 全局音乐快捷键
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_n:
                    muted = settings.toggle_music()
                    show_toast("音乐：关  [N]" if muted else "音乐：开  [N]",
                               (200, 210, 255), 1.5)
                    continue
                if ev.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    v = settings.change_volume(-0.1)
                    show_toast(f"音乐音量 {int(v * 100)}%", (200, 210, 255), 1.2)
                    continue
                if ev.key in (pygame.K_EQUALS, pygame.K_KP_PLUS):
                    v = settings.change_volume(0.1)
                    show_toast(f"音乐音量 {int(v * 100)}%", (200, 210, 255), 1.2)
                    continue

            if app_state == "menu":
                rects = get_menu_rects(len(menu_items))
                if ev.type == pygame.KEYDOWN:
                    if ev.key in (pygame.K_UP, pygame.K_w):
                        menu_sel = (menu_sel - 1) % len(menu_items)
                        settings.play(SND_MENU)
                    elif ev.key in (pygame.K_DOWN, pygame.K_s):
                        menu_sel = (menu_sel + 1) % len(menu_items)
                        settings.play(SND_MENU)
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        activate_menu(menu_sel)
                    elif ev.key == pygame.K_ESCAPE:
                        running = False
                elif ev.type == pygame.MOUSEMOTION:
                    for i, rect in enumerate(rects):
                        if rect.collidepoint(ev.pos) and menu_sel != i:
                            menu_sel = i
                            settings.play(SND_MENU)
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    for i, rect in enumerate(rects):
                        if rect.collidepoint(ev.pos):
                            menu_sel = i
                            activate_menu(i)
                            break

            elif app_state in ("help", "about"):
                if ev.type == pygame.KEYDOWN or (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1):
                    app_state = "menu"

            elif app_state == "level_select":
                n = len(LEVELS)
                cols = get_level_cols()
                if ev.type == pygame.KEYDOWN:
                    if ev.key in (pygame.K_UP, pygame.K_w):
                        level_sel = (level_sel - cols) % n
                        settings.play(SND_MENU)
                    elif ev.key in (pygame.K_DOWN, pygame.K_s):
                        level_sel = (level_sel + cols) % n
                        settings.play(SND_MENU)
                    elif ev.key in (pygame.K_LEFT, pygame.K_a):
                        level_sel = (level_sel - 1) % n
                        settings.play(SND_MENU)
                    elif ev.key in (pygame.K_RIGHT, pygame.K_d):
                        level_sel = (level_sel + 1) % n
                        settings.play(SND_MENU)
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        start_game(level_sel)
                        app_state = "playing"
                    elif ev.key == pygame.K_ESCAPE:
                        app_state = "menu"
                elif ev.type == pygame.MOUSEMOTION:
                    for i, rect in enumerate(get_level_rects()):
                        if rect.collidepoint(ev.pos) and level_sel != i:
                            level_sel = i
                            settings.play(SND_MENU)
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    for i, rect in enumerate(get_level_rects()):
                        if rect.collidepoint(ev.pos):
                            level_sel = i
                            start_game(level_sel)
                            app_state = "playing"
                            break

            elif app_state in ("playing", "dead", "level_clear", "win"):
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        if app_state == "playing":
                            app_state = "paused"
                            release_mouse()
                        else:
                            enter_menu()
                    elif app_state == "playing":
                        if ev.key == pygame.K_SPACE:
                            shoot()
                        elif ev.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                            idx = ev.key - pygame.K_1
                            if idx < len(gs.weapons):
                                switch_weapon(gs.weapons[idx])
                            else:
                                show_toast("尚未获得该武器", (255, 180, 120), 1.0)
                        elif ev.key == pygame.K_r:
                            reload_weapon()
                        elif ev.key == pygame.K_e:
                            try_open_door()
                        elif ev.key == pygame.K_m:
                            gs.show_map = not gs.show_map
                            show_toast("小地图：开" if gs.show_map else "小地图：关",
                                       (180, 220, 255), 1.1)
                        elif ev.key == pygame.K_F1:
                            gs.show_debug = not gs.show_debug
                            show_toast("输入调试：开" if gs.show_debug else "输入调试：关",
                                       (220, 220, 200), 1.1)
                    elif app_state == "dead":
                        if ev.key == pygame.K_r:
                            retry_level()
                            app_state = "playing"
                    elif app_state == "level_clear":
                        if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                            if advance_level():
                                app_state = "playing"
                    elif app_state == "win":
                        if ev.key == pygame.K_r:
                            start_game(0)
                            app_state = "playing"
                elif ev.type == pygame.MOUSEBUTTONDOWN and app_state == "playing":
                    if ev.button == 1:
                        shoot()
                    elif ev.button == 4:
                        cycle_weapon(-1)
                    elif ev.button == 5:
                        cycle_weapon(1)

            elif app_state == "paused":
                if ev.type == pygame.KEYDOWN:
                    if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_p):
                        resume_mouse()
                        app_state = "playing"
                    elif ev.key == pygame.K_r:
                        retry_level()
                        app_state = "playing"
                    elif ev.key in (pygame.K_ESCAPE, pygame.K_q):
                        enter_menu()
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    resume_mouse()
                    app_state = "playing"

        if not running:
            break

        # ---------- 更新 ----------
        if app_state == "playing":
            update_player(dt)
            update_enemies(dt)
            update_projectiles(dt)
            check_pickup()
            update_particles(dt)
            update_feedback(dt)
            if gs.shoot_cd > 0:
                gs.shoot_cd = max(0.0, gs.shoot_cd - dt)
            gs.t += dt
            gs.time_played += dt

            if gs.state == "dead":
                app_state = "dead"
                release_mouse()
            elif gs.state == "cleared":
                app_state = "level_clear"
                release_mouse()
                play(SND_LEVEL)
            elif gs.state == "win":
                app_state = "win"
                release_mouse()
                spawn_confetti()
                play(SND_LEVEL)

        elif app_state in ("dead", "level_clear", "win"):
            update_particles(dt)
            update_feedback(dt)
            gs.t += dt
            if app_state == "win":
                update_confetti(dt)

        elif app_state in ("menu", "help", "about", "level_select"):
            update_menu_fx(dt)

        # ---------- 绘制 ----------
        if app_state == "menu":
            draw_menu(menu_sel, menu_items, app_time)
        elif app_state == "help":
            draw_help()
        elif app_state == "about":
            draw_about()
        elif app_state == "level_select":
            draw_level_select(level_sel)
        else:
            draw_game()
            if app_state == "dead":
                draw_dead_overlay()
            elif app_state == "level_clear":
                draw_level_clear_overlay()
            elif app_state == "win":
                draw_win_overlay()
            elif app_state == "paused":
                draw_pause_overlay()

        pygame.display.flip()

    pygame.event.set_grab(False)
    pygame.mouse.set_visible(True)
    try:
        pygame.mixer.music.stop()
    except Exception:
        pass
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
