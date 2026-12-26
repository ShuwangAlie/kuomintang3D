"""2.0 2D 模式 —— DOOM 风格调试控制台（~ 或 F1 呼出）。

打开时暂停游戏更新，支持命令历史、Tab 补全与常用调试指令。
"""
import os, sys
import pygame
from r_settings import (
    WIN_W, EXPLOSIVE_ORDER, ZOMBIE_ORDER, ZOMBIE_STATS, BOSS_NAME, BOSS_STATS,
    FONT_XS, FONT_S, FONT_M,
)
from r_levels import LEVELS
from r_world import gs, INPUT, Zombie, explode, spawn_boss, start_game, show_toast

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)
import doom_ui as du

CONSOLE_H = 252
COMMANDS = [
    'help', 'pos', 'tp', 'hp', 'god', 'noclip', 'speed',
    'ammo', 'unlock', 'spawn', 'kill', 'boss', 'clear', 'level', 'time', 'close',
]


class Console:
    def __init__(self):
        self.active = False
        self.open_t = 0.0
        self.text = ''
        self.history = []
        self.hist_idx = 0
        self.lines = [
            'DOOM DEBUG CONSOLE  //  输入 help 查看命令列表',
            '提示：~ 或 F1 开关控制台，↑/↓ 翻历史，Tab 补全',
        ]

    def toggle(self):
        self.active = not self.active
        self.text = ''
        self.hist_idx = len(self.history)
        if self.active:
            self.open_t = 0.0
            INPUT['left'] = INPUT['right'] = INPUT['sprint'] = False
            INPUT['jump_pressed'] = False
            INPUT['throw_down'] = INPUT['throw_released'] = False

    def log(self, text, color=None):
        self.lines.append((text, color) if color else text)
        if len(self.lines) > 10:
            self.lines = self.lines[-10:]

    def handle_event(self, ev):
        """处理控制台按键；返回 True 表示事件已被消费。"""
        if not self.active:
            if (ev.type == pygame.KEYDOWN and gs.player
                    and (ev.key in (pygame.K_BACKQUOTE, pygame.K_F1)
                         or (ev.unicode and ev.unicode[0] in '`~·'))):
                self.toggle()
                return True
            return False
        if ev.type == pygame.QUIT:
            return False
        if ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_BACKQUOTE, pygame.K_F1, pygame.K_ESCAPE):
                self.toggle()
                return True
            if ev.key == pygame.K_RETURN or ev.key == pygame.K_KP_ENTER:
                cmd = self.text.strip()
                self.text = ''
                if cmd:
                    self.history.append(cmd)
                    self.hist_idx = len(self.history)
                    self.log('> ' + cmd, du.GOLD)
                    self.execute(cmd)
                return True
            if ev.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
                return True
            if ev.key == pygame.K_UP:
                if self.history:
                    self.hist_idx = max(0, self.hist_idx - 1)
                    self.text = self.history[self.hist_idx]
                return True
            if ev.key == pygame.K_DOWN:
                if self.history:
                    self.hist_idx = min(len(self.history), self.hist_idx + 1)
                    self.text = self.history[self.hist_idx] if self.hist_idx < len(self.history) else ''
                return True
            if ev.key == pygame.K_TAB:
                parts = self.text.split()
                if parts:
                    head = parts[0].lower()
                    matches = [c for c in COMMANDS if c.startswith(head)]
                    if len(matches) == 1:
                        self.text = matches[0] + (' ' if len(parts) == 1 else ' ' + ' '.join(parts[1:]))
                        self.log('补全：' + matches[0], du.BONE_DIM)
                return True
            if ev.unicode and 32 <= ord(ev.unicode[0]) < 127:
                if len(self.text) < 72:
                    self.text += ev.unicode
                return True
            return True
        if ev.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL,
                       pygame.KEYUP, pygame.TEXTINPUT):
            return True
        return False

    def execute(self, line):
        parts = line.split()
        if not parts:
            return
        cmd = parts[0].lower()
        args = parts[1:]
        p = gs.player
        d = gs.debug

        if cmd == 'help':
            self.log('命令：help pos tp <x> [y] hp <n> god noclip speed <0.5-3>')
            self.log('      ammo [kind] [n]|all  unlock  spawn <kind> [n]  kill  boss [kill]  clear  level <n>  time  close')
            self.log('炸药：' + ', '.join(EXPLOSIVE_ORDER))
            self.log('日军兵种：' + ', '.join(ZOMBIE_ORDER))
            self.log(f'BOSS：boss 召唤{BOSS_NAME} / boss kill 击败BOSS')
        elif cmd == 'pos':
            binfo = ''
            if gs.boss:
                binfo = f" BOSS={gs.boss.hp:.0f}/{gs.boss.max_hp:.0f}({gs.boss.phase})"
            self.log(f"X={p.get('x',0):.0f} Y={p.get('y',0):.0f} "
                     f"VX={p.get('vx',0):.0f} VY={p.get('vy',0):.0f} "
                     f"HP={p.get('hp',0):.0f} CAM={gs.cam_x:.0f} "
                     f"墓碑={sum(1 for t in gs.tombs if t.alive)}/{len(gs.tombs)} "
                     f"日军={len(gs.zombies)}{binfo}", du.GOLD)
        elif cmd == 'tp':
            try:
                x = float(args[0])
                y = float(args[1]) if len(args) > 1 else None
            except (IndexError, ValueError):
                self.log('用法：tp <x> [y]', du.RED_BRIGHT)
                return
            x = max(0.0, min(gs.level['width'] - p['w'], x))
            if y is None:
                ground = None
                for (sx, sy, sw, sh) in gs.solids:
                    if sx <= x <= sx + sw and sy >= 400 and (ground is None or sy < ground):
                        ground = sy
                y = (ground if ground is not None else 520) - p['h'] - 2
            p['x'], p['y'] = x, y
            p['vx'] = p['vy'] = 0.0
            p['safe_x'], p['safe_y'] = x, y
            self.log(f'已传送至 X={x:.0f} Y={y:.0f}', du.GOLD)
        elif cmd == 'hp':
            try:
                v = int(args[0])
            except (IndexError, ValueError):
                self.log('用法：hp <0-100>', du.RED_BRIGHT)
                return
            p['hp'] = max(0, min(100, v))
            if p['hp'] <= 0:
                gs.state = 'dead'
            self.log(f'生命设为 {p["hp"]}', du.GOLD)
        elif cmd == 'god':
            d['god'] = not d['god']
            self.log('无敌模式：' + ('开启' if d['god'] else '关闭'), du.GOLD)
        elif cmd == 'noclip':
            d['noclip'] = not d['noclip']
            p['noclip'] = d['noclip']
            self.log('穿墙模式：' + ('开启' if d['noclip'] else '关闭'), du.GOLD)
        elif cmd == 'speed':
            try:
                v = float(args[0])
            except (IndexError, ValueError):
                self.log('用法：speed <0.5-3.0>', du.RED_BRIGHT)
                return
            d['speed_mult'] = max(0.5, min(3.0, v))
            self.log(f'移动倍率：{d["speed_mult"]:.2f}x', du.GOLD)
        elif cmd == 'ammo':
            if not args or args[0] == 'all':
                defaults = {'tnt': 12, 'grenade': 24, 'molotov': 10, 'cluster': 6}
                for k in EXPLOSIVE_ORDER:
                    gs.ammo[k] = defaults[k]
                self.log('全部炸药包已补满', du.GOLD)
            else:
                kind = args[0]
                if kind not in EXPLOSIVE_ORDER:
                    self.log('未知炸药：' + kind, du.RED_BRIGHT)
                    return
                if len(args) > 1:
                    try:
                        gs.ammo[kind] = max(0, int(args[1]))
                    except ValueError:
                        self.log('数量需为整数', du.RED_BRIGHT)
                        return
                self.log(f'{kind} 弹药：{gs.ammo[kind]}', du.GOLD)
        elif cmd == 'unlock':
            gs.unlocked = list(EXPLOSIVE_ORDER)
            self.log('已解锁全部 4 种老式炸药包', du.GOLD)
        elif cmd == 'spawn':
            kind = args[0] if args else 'grunt'
            if kind not in ZOMBIE_STATS:
                self.log('未知兵种：' + kind + '  可选：' + ', '.join(ZOMBIE_ORDER), du.RED_BRIGHT)
                return
            try:
                n = max(1, min(12, int(args[1]) if len(args) > 1 else 1))
            except ValueError:
                n = 1
            bottom = p['y'] + p['h']
            for i in range(n):
                x = p['x'] + p['w'] * 0.5 + p['facing'] * (150 + i * 40)
                gs.zombies.append(Zombie(kind, x, bottom))
            self.log(f'已生成 {n} 个 {ZOMBIE_STATS[kind]["name"]}', du.GOLD)
        elif cmd == 'kill':
            for t in gs.tombs:
                if t.alive:
                    explode(t.cx, t.cy, 130, 9999, 'tnt')
            self.log(f'已炸毁本关全部墓碑（BOSS「{BOSS_NAME}」将在地图尽头刷新）', du.GOLD)
        elif cmd == 'boss':
            if args and args[0].lower() == 'kill':
                b = gs.boss or spawn_boss()
                b.hp = 1
                explode(b.cx, b.cy, 200, 9999, 'tnt')
                self.log(f'已击败 BOSS「{BOSS_NAME}」', du.GOLD)
            elif gs.boss:
                b = gs.boss
                if b.alive:
                    self.log(f'{BOSS_NAME}：HP={b.hp:.0f}/{b.max_hp:.0f} '
                             f'阶段={b.phase} X={b.x:.0f}', du.GOLD)
                else:
                    self.log(f'{BOSS_NAME} 已被击败', du.GOLD)
            else:
                b = spawn_boss()
                self.log(f'已在地图尽头召唤 BOSS「{BOSS_NAME}」'
                         f'（HP={b.max_hp:.0f}）', du.GOLD)
        elif cmd == 'clear':
            cnt = len(gs.zombies)
            gs.zombies.clear()
            gs.projectiles.clear()
            self.log(f'已清除 {cnt} 个日军小人与所有投掷物', du.GOLD)
        elif cmd == 'level':
            try:
                n = int(args[0])
            except (IndexError, ValueError):
                self.log('用法：level <1-' + str(len(LEVELS)) + '>', du.RED_BRIGHT)
                return
            if 1 <= n <= len(LEVELS):
                start_game(n - 1)
                self.log(f'已跳转至第 {n} 关：{LEVELS[n-1]["name"]}', du.GOLD)
            else:
                self.log('关卡超出范围', du.RED_BRIGHT)
        elif cmd == 'time':
            self.log(f'本关用时 {gs.time_played:.1f} 秒，得分 {gs.score}', du.GOLD)
        elif cmd in ('close', 'exit', 'quit'):
            self.toggle()
        else:
            self.log('未知命令：' + cmd + '（输入 help 查看）', du.RED_BRIGHT)

    def draw(self, screen, t):
        if not self.active:
            return
        self.open_t = min(1.0, self.open_t + 0.25)
        ease = 1 - (1 - self.open_t) ** 3
        h = max(34, int(CONSOLE_H * ease))
        panel = pygame.Surface((WIN_W, h), pygame.SRCALPHA)
        panel.fill((12, 10, 12, 232))
        panel.blit(du.metal_surface(WIN_W, 34, 41, dark=True), (0, 0))
        pygame.draw.line(panel, du.RED, (0, 0), (WIN_W, 0), 3)
        pygame.draw.line(panel, du.RED, (0, 33), (WIN_W, 33), 2)
        du.bevel_text(panel, FONT_S, 'DOOM DEBUG CONSOLE  //  ~ / F1 关闭',
                      (16, 6), du.RED_BRIGHT, highlight=(255, 140, 100))
        stat = f'LEVEL {gs.level_index + 1}/{len(LEVELS)}  ' \
               f'X={gs.player.get("x", 0):.0f}  GOD={"ON" if gs.debug["god"] else "OFF"}'
        du.bevel_text(panel, FONT_XS, stat, (WIN_W - 16 - FONT_XS.size(stat)[0], 9), du.BONE_DIM)

        # 输出历史
        y = 44
        for item in self.lines[-7:]:
            if y + 20 > h - 42:
                break
            txt, col = item if isinstance(item, tuple) else (item, du.BONE)
            du.bevel_text(panel, FONT_XS, txt[:130], (16, y), col)
            y += 21

        # 命令行
        cy = h - 36
        pygame.draw.rect(panel, (28, 22, 22), (10, cy, WIN_W - 20, 30))
        pygame.draw.rect(panel, du.RED_DARK, (10, cy, WIN_W - 20, 30), 1)
        du.bevel_text(panel, FONT_S, '>', (18, cy + 3), du.GOLD)
        cmd_surf = FONT_S.render(self.text, True, (245, 238, 220))
        panel.blit(cmd_surf, (38, cy + 4))
        if int(t * 3) % 2 == 0:
            cx = 38 + cmd_surf.get_width()
            pygame.draw.rect(panel, du.GOLD, (cx + 2, cy + 6, 9, 18))
        screen.blit(panel, (0, 0))


console = Console()
