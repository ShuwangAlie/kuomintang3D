"""第一人称渲染、精灵投射、武器动画、HUD 和小地图。"""
import pygame, math
from settings import (
    W, H, HALF_H, WIN_W, WIN_H, GAME_H, HUD_H, TEX, DARK_STEPS,
    screen, canvas, held_keys,
    FONT_XS, FONT_S, FONT_M, FONT_L, FONT_BOSS,
    WEAPONS,
)
from art import (
    WALL_VARIANTS, WALL_CHARS, ENEMY_IMGS, DEAD_IMGS,
    BOSS_NORMAL, BOSS_RAGE, BOSS_DEAD, BOSS_AURA,
    ITEM_IMGS, ITEM_MAP, PROJECTILE_IMG,
    KEY_GOLD_IMG, KEY_SILVER_IMG,
)
from levels import LEVELS, get_env
from world import gs, grid, MAP_W, MAP_H


# ============================ 3D 渲染 ============================
# 墙体纹理列缓存：同一 (字符, 亮度, 纹理列, 高度) 只缩放一次
_wall_col_cache = {}

def _wall_column(char, shade, texX, height):
    key = (char, shade, texX, height)
    surf = _wall_col_cache.get(key)
    if surf is None:
        tex = WALL_VARIANTS[char][shade]
        col = tex.subsurface((texX, 0, 1, TEX))
        surf = pygame.transform.scale(col, (1, height))
        if len(_wall_col_cache) > 8000:
            _wall_col_cache.clear()
        _wall_col_cache[key] = surf
    return surf

def render_world():
    ceil, floor = get_env(gs.level_index)
    canvas.blit(ceil, (0, 0))
    canvas.blit(floor, (0, HALF_H))
    shade_k = gs.level.get("shade", 1.0) if gs.level else 1.0

    for x in range(W):
        cameraX = 2.0 * x / W - 1.0
        rayDirX = gs.dirX + gs.planeX * cameraX
        rayDirY = gs.dirY + gs.planeY * cameraX

        mapX, mapY = int(gs.posX), int(gs.posY)
        deltaDistX = abs(1.0 / rayDirX) if rayDirX else 1e30
        deltaDistY = abs(1.0 / rayDirY) if rayDirY else 1e30

        if rayDirX < 0:
            stepX, sideDistX = -1, (gs.posX - mapX) * deltaDistX
        else:
            stepX, sideDistX = 1, (mapX + 1.0 - gs.posX) * deltaDistX
        if rayDirY < 0:
            stepY, sideDistY = -1, (gs.posY - mapY) * deltaDistY
        else:
            stepY, sideDistY = 1, (mapY + 1.0 - gs.posY) * deltaDistY

        side = 0
        wall_char = '#'
        for _ in range(512):
            if sideDistX < sideDistY:
                sideDistX += deltaDistX
                mapX += stepX
                side = 0
            else:
                sideDistY += deltaDistY
                mapY += stepY
                side = 1
            if mapX < 0 or mapY < 0 or mapX >= MAP_W or mapY >= MAP_H:
                wall_char = '#'
                break
            c = grid[mapY][mapX]
            if c in WALL_CHARS:
                wall_char = c
                break

        perpDist = (sideDistX - deltaDistX) if side == 0 else (sideDistY - deltaDistY)
        if perpDist < 0.05:
            perpDist = 0.05
        gs.zbuf[x] = perpDist

        lineHeight = min(int(H / perpDist), H * 3)
        lineHeight = max(2, (lineHeight + 1) // 2 * 2)
        drawStart = HALF_H - lineHeight // 2

        if side == 0:
            wallX = gs.posY + perpDist * rayDirY
        else:
            wallX = gs.posX + perpDist * rayDirX
        wallX -= math.floor(wallX)
        texX = int(wallX * TEX)
        if side == 0 and rayDirX > 0: texX = TEX - texX - 1
        if side == 1 and rayDirY < 0: texX = TEX - texX - 1
        texX = max(0, min(TEX - 1, texX))

        # 视距更远：亮度随距离缓慢衰减，远处墙体仍可辨认
        shade = int(perpDist * 0.50 * shade_k) + (2 if side == 1 else 0)
        shade = max(0, min(DARK_STEPS - 1, shade))

        if wall_char not in WALL_VARIANTS:
            wall_char = '#'
        col = _wall_column(wall_char, shade, texX, lineHeight)
        canvas.blit(col, (x, drawStart))

def project_point(wx, wy):
    dx, dy = wx - gs.posX, wy - gs.posY
    det = gs.planeX * gs.dirY - gs.dirX * gs.planeY
    if abs(det) < 1e-9:
        return None
    invDet = 1.0 / det
    transX = invDet * (gs.dirY * dx - gs.dirX * dy)
    transY = invDet * (-gs.planeY * dx + gs.planeX * dy)
    if transY <= 0.14:
        return None
    screenX = (W / 2.0) * (1.0 + transX / transY)
    yBottom = HALF_H + H / (2.0 * transY)
    return transX, transY, screenX, yBottom

def draw_billboard(img, wx, wy, h_factor, z=0.0, alpha=255, flash=None, strips=8):
    p = project_point(wx, wy)
    if p is None:
        return
    _, transY, screenX, yBottom = p
    spriteH = int(H * h_factor / transY)
    if spriteH <= 0:
        return
    iw, ih = img.get_width(), img.get_height()
    spriteW = max(1, int(spriteH * iw / ih))
    if screenX + spriteW // 2 < 0 or screenX - spriteW // 2 > W:
        return
    yTop = int(yBottom - spriteH - z * H / transY)
    img2 = pygame.transform.scale(img, (spriteW, spriteH))
    if flash is not None:
        img2 = img2.copy()
        img2.fill(flash, special_flags=pygame.BLEND_RGB_ADD)
    if alpha < 255:
        img2.set_alpha(max(0, min(255, alpha)))
    strips = max(1, min(strips, spriteW))
    for i in range(strips):
        cs = i * spriteW // strips
        ce = (i + 1) * spriteW // strips
        if ce <= cs:
            continue
        screen_col = int(screenX) - spriteW // 2 + (cs + ce) // 2
        if screen_col < 0 or screen_col >= W:
            continue
        if gs.zbuf[screen_col] < transY:
            continue
        try:
            sub = img2.subsurface((cs, 0, max(1, ce - cs), spriteH))
            canvas.blit(sub, (int(screenX) - spriteW // 2 + cs, yTop))
        except Exception:
            pass

def draw_particle(p):
    pj = project_point(p.x, p.y)
    if pj is None:
        return
    _, transY, screenX, yBottom = pj
    px = int(screenX)
    if px < 0 or px >= W:
        return
    if gs.zbuf[px] < transY:
        return
    size = max(1, int(p.size * H / transY))
    py = int(yBottom - p.z * H / transY)
    k = max(0.0, min(1.0, p.life / max(0.001, p.max_life)))
    col = tuple(int(c * (0.45 + 0.55 * k)) for c in p.color)
    pygame.draw.rect(canvas, col, (px - size // 2, py - size // 2, size, size))

def render_sprites():
    sprites = []
    for e in gs.enemies:
        if e.kind == 'boss':
            if e.alive and e.awake and e.phase >= 2:
                sprites.append((e.x, e.y, 'bossaura', e))
            sprites.append((e.x, e.y, 'enemy', e))
        else:
            sprites.append((e.x, e.y, 'enemy', e))

    for y in range(MAP_H):
        for x in range(MAP_W):
            c = grid[y][x]
            if c in ITEM_MAP:
                sprites.append((x + 0.5, y + 0.5, 'item', c))

    for p in gs.particles:
        sprites.append((p.x, p.y, 'particle', p))
    for p in gs.projectiles:
        sprites.append((p.x, p.y, 'projectile', p))

    sprites.sort(key=lambda s: -((s[0] - gs.posX) ** 2 + (s[1] - gs.posY) ** 2))

    for sx, sy, kind, obj in sprites:
        if kind == 'enemy':
            e = obj
            if e.kind == 'boss':
                img = BOSS_RAGE if (e.alive and e.phase >= 3) else BOSS_NORMAL
                if not e.alive:
                    img = BOSS_DEAD
                hf = 1.05
                if not e.alive:
                    alpha = int(255 * (1.0 - max(0.0, e.death_t) / 0.55))
                    draw_billboard(img, sx, sy, hf, 0.0, alpha=alpha, strips=10)
                else:
                    flash = None
                    if e.hit_flash > 0:
                        flash = (120, 30, 20)
                    elif e.attack_anim > 0:
                        flash = (60, 0, 0)
                    draw_billboard(img, sx, sy, hf, 0.0, flash=flash, strips=10)
            else:
                if e.alive:
                    frame = int(gs.t * 7.0 + e.bob) % 2
                    img = ENEMY_IMGS[e.kind][frame]
                    hf = 0.85
                    z = 0.012 * abs(math.sin(gs.t * 5 + e.bob)) if e.awake else 0.0
                    flash = None
                    if e.hit_flash > 0:
                        flash = (110, 20, 20)
                    elif e.attack_anim > 0:
                        flash = (50, 0, 0)
                    draw_billboard(img, sx, sy, hf, z, flash=flash, strips=8)
                else:
                    alpha = int(255 * (1.0 - max(0.0, e.death_t) / 0.40))
                    draw_billboard(DEAD_IMGS[e.kind], sx, sy, 0.55, 0.0, alpha=alpha, strips=8)
        elif kind == 'bossaura':
            e = obj
            a = int(70 + 45 * (0.5 + 0.5 * math.sin(gs.t * 4.0)))
            draw_billboard(BOSS_AURA, sx, sy, 1.55, 0.0, alpha=a, strips=6)
        elif kind == 'item':
            name = ITEM_MAP[obj]
            img = ITEM_IMGS[name]
            is_key = name in ('goldkey', 'silverkey')
            hf = 0.15 if is_key else 0.30
            z = 0.12 + 0.045 * math.sin(gs.t * 2.4 + sx * 1.7 + sy * 2.1)
            draw_billboard(img, sx, sy, hf, z, strips=4)
        elif kind == 'particle':
            draw_particle(obj)
        elif kind == 'projectile':
            draw_billboard(PROJECTILE_IMG, sx, sy, 0.22, 0.50, strips=4)

# ============================ 武器 / 屏幕效果 ============================
def _build_rifle(p, muzzle, walk, move):
    """把一帧步枪 + 双手画到透明贴图上（p: 换弹进度 0~1）。"""
    s = pygame.Surface((300, 300), pygame.SRCALPHA)
    cx = 150
    base = 300

    metal_d = (34, 36, 42)
    metal = (58, 62, 70)
    metal_l = (92, 98, 108)
    hi = (150, 158, 170)
    wood_d = (64, 41, 22)
    wood = (108, 70, 36)
    wood_l = (144, 100, 54)
    sleeve = (78, 86, 58)
    sleeve_d = (52, 60, 40)
    skin = (218, 172, 132)
    glove = (176, 140, 102)
    glove_d = (126, 96, 66)

    # 手部随行走 / 换弹移动
    lx = cx - 22 + math.sin(walk + math.pi) * 2.4 * move
    ly = 128 + math.cos(walk * 2.0) * 2.0 * move
    rx = cx + 24 + math.sin(walk) * 2.4 * move
    ry = 196 + math.cos(walk * 2.0 + 1.0) * 2.0 * move
    if p < 1.0:
        k = math.sin(math.pi * p)
        lx -= 8 * k
        ly += 20 * k
        rx += 3 * k
        ry += 12 * k

    # 换弹时弹匣下落再上膛
    mag_off = 0.0
    if p < 1.0:
        if p < 0.5:
            mag_off = (p / 0.5) * 58.0
        else:
            t = min(1.0, (p - 0.5) / 0.30)
            mag_off = (1.0 - t) * 58.0

    # 前臂（置于枪身之后）
    pygame.draw.polygon(s, sleeve_d, [
        (cx - 108, base + 30), (cx - 34, base - 44), (lx - 14, ly + 14), (lx - 34, ly + 34)])
    pygame.draw.polygon(s, sleeve, [
        (cx - 96, base + 30), (cx - 30, base - 30), (lx - 10, ly + 12), (lx - 26, ly + 26)])
    pygame.draw.polygon(s, sleeve_d, [
        (cx + 112, base + 30), (cx + 40, base - 54), (rx + 16, ry + 16), (rx + 40, ry + 36)])
    pygame.draw.polygon(s, sleeve, [
        (cx + 100, base + 30), (cx + 34, base - 38), (rx + 12, ry + 12), (rx + 32, ry + 28)])

    # 枪托
    pygame.draw.polygon(s, wood_d, [
        (cx - 44, base + 20), (cx + 52, base + 20), (cx + 36, 158), (cx - 24, 158)])
    pygame.draw.polygon(s, wood, [
        (cx - 38, base + 20), (cx + 44, base + 20), (cx + 30, 162), (cx - 20, 162)])
    pygame.draw.line(s, wood_l, (cx - 14, 168), (cx - 26, base + 16), 3)
    pygame.draw.line(s, wood_d, (cx + 26, 168), (cx + 38, base + 16), 3)

    # 枪管
    pygame.draw.polygon(s, metal_d, [
        (cx - 11, 44), (cx + 11, 44), (cx + 14, 132), (cx - 14, 132)])
    pygame.draw.polygon(s, metal, [
        (cx - 8, 44), (cx + 8, 44), (cx + 10, 132), (cx - 10, 132)])
    pygame.draw.line(s, hi, (cx - 4, 46), (cx - 6, 128), 2)
    pygame.draw.line(s, metal_d, (cx + 6, 46), (cx + 8, 128), 2)

    # 准星 / 枪口
    pygame.draw.rect(s, metal_d, (cx - 10, 40, 20, 7))
    pygame.draw.rect(s, metal_l, (cx - 2, 27, 5, 15))
    pygame.draw.rect(s, metal_d, (cx - 7, 24, 15, 4))

    # 木质护木
    pygame.draw.polygon(s, wood, [
        (cx - 21, 88), (cx + 21, 88), (cx + 24, 132), (cx - 24, 132)])
    pygame.draw.polygon(s, wood_d, [
        (cx + 12, 88), (cx + 21, 88), (cx + 24, 132), (cx + 13, 132)])
    pygame.draw.line(s, wood_l, (cx - 17, 92), (cx - 20, 128), 2)
    for gy in (98, 108, 118):
        pygame.draw.line(s, wood_d, (cx - 16, gy), (cx + 16, gy), 1)

    # 机匣
    pygame.draw.rect(s, metal, (cx - 26, 132, 52, 34))
    pygame.draw.rect(s, metal_d, (cx - 26, 132, 52, 34), 1)
    pygame.draw.line(s, metal_l, (cx - 24, 134), (cx + 24, 134), 2)
    pygame.draw.rect(s, metal_d, (cx + 2, 140, 18, 9))
    pygame.draw.line(s, hi, (cx + 4, 142), (cx + 18, 142), 1)
    pygame.draw.rect(s, metal_l, (cx - 20, 150, 34, 3))

    # 扳机护圈
    pygame.draw.arc(s, metal_d, (cx - 2, 166, 26, 26), math.pi, math.tau, 3)

    # 弹匣（换弹时下落 / 回位）
    mx = cx - 6
    my = 166 + mag_off
    pygame.draw.polygon(s, metal_d, [
        (mx - 14, my), (mx + 16, my), (mx + 13, my + 44), (mx - 1, my + 52), (mx - 15, my + 38)])
    pygame.draw.polygon(s, metal, [
        (mx - 10, my + 2), (mx + 12, my + 2), (mx + 9, my + 40), (mx - 1, my + 46), (mx - 11, my + 34)])
    pygame.draw.line(s, hi, (mx + 9, my + 4), (mx + 6, my + 38), 1)
    pygame.draw.rect(s, (198, 152, 62), (mx - 8, my + 38, 10, 5))
    pygame.draw.rect(s, (140, 104, 40), (mx - 8, my + 38, 10, 5), 1)

    # 握把
    pygame.draw.polygon(s, wood_d, [
        (cx + 14, 160), (cx + 33, 168), (cx + 29, 216), (cx + 10, 206)])
    pygame.draw.polygon(s, wood, [
        (cx + 17, 163), (cx + 30, 170), (cx + 26, 212), (cx + 13, 203)])
    for gy in (172, 182, 192, 202):
        pygame.draw.line(s, wood_d, (cx + 18, gy), (cx + 28, gy + 3), 1)

    # 袖口
    pygame.draw.ellipse(s, sleeve_d, (lx - 19, ly + 9, 25, 16))
    pygame.draw.ellipse(s, sleeve, (lx - 16, ly + 10, 19, 12))
    pygame.draw.ellipse(s, sleeve_d, (rx + 10, ry + 10, 25, 16))
    pygame.draw.ellipse(s, sleeve, (rx + 12, ry + 11, 19, 12))

    # 左手（护木）
    pygame.draw.ellipse(s, glove, (lx - 10, ly - 7, 21, 15))
    pygame.draw.ellipse(s, glove_d, (lx - 10, ly - 7, 21, 15), 1)
    pygame.draw.ellipse(s, glove_d, (lx - 9, ly + 3, 20, 5))
    for i in range(3):
        pygame.draw.line(s, glove_d, (lx - 6 + i * 5, ly - 1), (lx - 5 + i * 5, ly + 5), 1)
    pygame.draw.ellipse(s, skin, (lx + 6, ly + 1, 6, 5))

    # 右手（握把）
    pygame.draw.ellipse(s, glove, (rx - 10, ry - 8, 21, 16))
    pygame.draw.ellipse(s, glove_d, (rx - 10, ry - 8, 21, 16), 1)
    pygame.draw.ellipse(s, glove_d, (rx - 9, ry + 4, 20, 5))
    for i in range(3):
        pygame.draw.line(s, glove_d, (rx - 5 + i * 5, ry - 1), (rx - 4 + i * 5, ry + 6), 1)

    # 枪口火焰
    if muzzle > 0:
        m = max(0.0, min(1.0, muzzle / 0.075))
        fx, fy = cx, 24
        size = int(6 + 11 * m)
        pygame.draw.circle(s, (255, 190, 70), (fx, fy), size)
        pygame.draw.circle(s, (255, 236, 170), (fx, fy), max(2, size // 2))
        for i in range(7):
            a = i * math.tau / 7 + 0.3
            x2 = fx + math.cos(a) * (size + 7)
            y2 = fy + math.sin(a) * (size + 7)
            x3 = fx + math.cos(a + 0.45) * (size * 0.5)
            y3 = fy + math.sin(a + 0.45) * (size * 0.5)
            pygame.draw.polygon(s, (255, 205, 80), [(fx, fy), (x2, y2), (x3, y3)])
        pygame.draw.circle(s, (255, 255, 245), (fx, fy), max(2, size // 3))
    return s

# ---------------- 其它武器 ----------------
SLEEVE = (78, 86, 58)
SLEEVE_D = (52, 60, 40)
SKIN = (218, 172, 132)
GLOVE = (176, 140, 102)
GLOVE_D = (126, 96, 66)

def _draw_arms(s, cx, base, lx, ly, rx, ry):
    pygame.draw.polygon(s, SLEEVE_D, [
        (cx - 112, base + 30), (cx - 34, base - 44),
        (lx - 14, ly + 14), (lx - 32, ly + 32)])
    pygame.draw.polygon(s, SLEEVE, [
        (cx - 98, base + 30), (cx - 30, base - 30),
        (lx - 10, ly + 12), (lx - 25, ly + 26)])
    pygame.draw.polygon(s, SLEEVE_D, [
        (cx + 116, base + 30), (cx + 42, base - 52),
        (rx + 16, ry + 16), (rx + 38, ry + 34)])
    pygame.draw.polygon(s, SLEEVE, [
        (cx + 102, base + 30), (cx + 36, base - 40),
        (rx + 12, ry + 12), (rx + 30, ry + 28)])

def _draw_hand(s, hx, hy, cuff_dx=0):
    pygame.draw.ellipse(s, SLEEVE_D, (hx - 16 + cuff_dx, hy + 18, 27, 18))
    pygame.draw.ellipse(s, SLEEVE, (hx - 13 + cuff_dx, hy + 19, 21, 13))
    pygame.draw.ellipse(s, GLOVE, (hx - 11, hy - 8, 22, 16))
    pygame.draw.ellipse(s, GLOVE_D, (hx - 11, hy - 8, 22, 16), 1)
    pygame.draw.ellipse(s, GLOVE_D, (hx - 10, hy + 4, 21, 5))
    for i in range(3):
        pygame.draw.line(s, GLOVE_D, (hx - 6 + i * 5, hy - 1),
                         (hx - 5 + i * 5, hy + 5), 1)
    pygame.draw.ellipse(s, SKIN, (hx + 7, hy + 1, 7, 5))

def _flash(s, fx, fy, muzzle, scale=1.0):
    if muzzle <= 0:
        return
    m = max(0.0, min(1.0, muzzle / 0.085))
    size = int((5 + 10 * m) * scale)
    pygame.draw.circle(s, (255, 190, 70), (fx, fy), size)
    pygame.draw.circle(s, (255, 236, 170), (fx, fy), max(2, size // 2))
    for i in range(7):
        a = i * math.tau / 7 + 0.3
        x2 = fx + math.cos(a) * (size + 6)
        y2 = fy + math.sin(a) * (size + 6)
        x3 = fx + math.cos(a + 0.45) * (size * 0.5)
        y3 = fy + math.sin(a + 0.45) * (size * 0.5)
        pygame.draw.polygon(s, (255, 205, 80), [(fx, fy), (x2, y2), (x3, y3)])
    pygame.draw.circle(s, (255, 255, 245), (fx, fy), max(2, size // 3))

def _reload_mag_off(p, travel):
    if p >= 1.0:
        return 0.0
    if p < 0.5:
        return (p / 0.5) * travel
    t = min(1.0, (p - 0.5) / 0.30)
    return (1.0 - t) * travel

def _build_pistol(p, muzzle, walk, move):
    s = pygame.Surface((300, 300), pygame.SRCALPHA)
    cx, base = 150, 300
    metal_d, metal, metal_l, hi = (34, 36, 42), (62, 66, 74), (98, 104, 114), (156, 164, 176)
    grip_d, grip, grip_l = (52, 40, 28), (86, 64, 40), (122, 92, 56)

    lx = cx - 6 + math.sin(walk + math.pi) * 1.8 * move
    ly = 188 + math.cos(walk * 2.0) * 1.4 * move
    rx = cx + 12 + math.sin(walk) * 1.8 * move
    ry = 180 + math.cos(walk * 2.0 + 1.0) * 1.4 * move
    if p < 1.0:
        k = math.sin(math.pi * p)
        lx -= 4 * k; ly += 16 * k
        rx += 4 * k; ry += 18 * k
    mag_off = _reload_mag_off(p, 40.0)

    _draw_arms(s, cx, base, lx, ly, rx, ry)

    # 握把 / 弹匣井
    pygame.draw.polygon(s, grip_d, [
        (cx - 18, 122), (cx + 14, 122), (cx + 16, 194), (cx - 14, 206)])
    pygame.draw.polygon(s, grip, [
        (cx - 14, 126), (cx + 11, 126), (cx + 12, 190), (cx - 10, 199)])
    for gy in (140, 156, 172, 188):
        pygame.draw.line(s, grip_l, (cx - 8, gy), (cx + 8, gy + 2), 2)

    # 套筒 / 枪管
    pygame.draw.rect(s, metal_d, (cx - 23, 96, 48, 32))
    pygame.draw.rect(s, metal, (cx - 21, 98, 44, 28))
    pygame.draw.rect(s, metal_l, (cx - 19, 102, 40, 4))
    pygame.draw.rect(s, metal_d, (cx + 3, 106, 17, 9))
    pygame.draw.line(s, hi, (cx + 5, 108), (cx + 18, 108), 1)
    pygame.draw.rect(s, metal_d, (cx - 9, 78, 18, 20))
    pygame.draw.rect(s, metal, (cx - 6, 78, 12, 20))
    pygame.draw.rect(s, hi, (cx - 2, 70, 4, 10))
    pygame.draw.rect(s, metal_d, (cx - 12, 84, 24, 4))
    pygame.draw.arc(s, metal_d, (cx - 4, 128, 28, 26), math.pi, math.tau, 3)

    # 弹匣（换弹时从握把滑出）
    mx, my = cx - 7, 188 + mag_off
    pygame.draw.rect(s, metal_d, (mx - 7, my, 16, 34))
    pygame.draw.rect(s, metal_l, (mx - 5, my + 2, 12, 30))
    pygame.draw.rect(s, (198, 152, 62), (mx - 5, my + 28, 12, 4))

    _draw_hand(s, lx, ly, cuff_dx=-3)
    _draw_hand(s, rx, ry, cuff_dx=4)
    _flash(s, cx, 70, muzzle, 0.72)
    return s

def _build_smg(p, muzzle, walk, move):
    s = pygame.Surface((300, 300), pygame.SRCALPHA)
    cx, base = 150, 300
    metal_d, metal, metal_l, hi = (32, 34, 40), (58, 62, 70), (92, 98, 108), (150, 158, 170)
    grip_d, grip = (40, 34, 28), (72, 56, 38)

    lx = cx - 18 + math.sin(walk + math.pi) * 2.2 * move
    ly = 160 + math.cos(walk * 2.0) * 1.8 * move
    rx = cx + 24 + math.sin(walk) * 2.2 * move
    ry = 192 + math.cos(walk * 2.0 + 1.0) * 1.8 * move
    if p < 1.0:
        k = math.sin(math.pi * p)
        lx -= 5 * k; ly += 18 * k
        rx += 3 * k; ry += 12 * k
    mag_off = _reload_mag_off(p, 62.0)

    _draw_arms(s, cx, base, lx, ly, rx, ry)

    # 折叠枪托
    pygame.draw.line(s, metal_d, (cx - 30, 142), (cx - 78, 190), 5)
    pygame.draw.line(s, metal_l, (cx - 30, 145), (cx - 76, 192), 2)
    pygame.draw.line(s, metal_d, (cx - 26, 168), (cx - 66, 214), 4)
    pygame.draw.rect(s, metal_d, (cx - 80, 188, 12, 34))

    # 枪身
    pygame.draw.rect(s, metal_d, (cx - 34, 116, 68, 48))
    pygame.draw.rect(s, metal, (cx - 31, 119, 62, 42))
    pygame.draw.line(s, metal_l, (cx - 29, 122), (cx + 28, 122), 2)
    pygame.draw.rect(s, metal_d, (cx - 26, 132, 24, 9))
    pygame.draw.rect(s, hi, (cx - 24, 134, 20, 2))
    pygame.draw.rect(s, metal, (cx + 22, 128, 12, 10))

    # 枪管 / 护筒
    pygame.draw.rect(s, metal_d, (cx - 10, 54, 20, 66))
    pygame.draw.rect(s, metal, (cx - 7, 54, 14, 66))
    pygame.draw.line(s, hi, (cx - 3, 56), (cx - 3, 116), 2)
    pygame.draw.rect(s, metal_d, (cx - 13, 50, 26, 7))
    pygame.draw.rect(s, metal_d, (cx - 3, 40, 6, 12))
    pygame.draw.rect(s, metal_l, (cx - 6, 37, 12, 4))

    # 长弹匣
    mx, my = cx - 16, 162 + mag_off
    pygame.draw.polygon(s, metal_d, [
        (mx, my), (mx + 22, my), (mx + 19, my + 66), (mx + 3, my + 70), (mx - 3, my + 58)])
    pygame.draw.polygon(s, metal, [
        (mx + 3, my + 3), (mx + 19, my + 3), (mx + 16, my + 62),
        (mx + 4, my + 64), (mx + 1, my + 55)])
    pygame.draw.line(s, hi, (mx + 16, my + 5), (mx + 13, my + 58), 1)
    pygame.draw.rect(s, (198, 152, 62), (mx + 3, my + 58, 14, 5))

    # 握把 / 扳机
    pygame.draw.polygon(s, grip_d, [
        (cx + 18, 162), (cx + 38, 170), (cx + 33, 218), (cx + 12, 207)])
    pygame.draw.polygon(s, grip, [
        (cx + 21, 165), (cx + 34, 172), (cx + 30, 213), (cx + 15, 204)])
    pygame.draw.arc(s, metal_d, (cx + 2, 158, 26, 26), math.pi, math.tau, 3)

    _draw_hand(s, lx, ly, cuff_dx=-4)
    _draw_hand(s, rx, ry, cuff_dx=4)
    _flash(s, cx, 38, muzzle, 0.92)
    return s

def _build_shotgun(p, muzzle, walk, move):
    s = pygame.Surface((300, 300), pygame.SRCALPHA)
    cx, base = 150, 300
    metal_d, metal, metal_l, hi = (34, 36, 42), (64, 68, 76), (102, 108, 118), (158, 166, 178)
    wood_d, wood, wood_l = (64, 41, 22), (108, 70, 36), (150, 104, 56)

    lx = cx - 16 + math.sin(walk + math.pi) * 2.4 * move
    ly = 128 + math.cos(walk * 2.0) * 2.0 * move
    rx = cx + 22 + math.sin(walk) * 2.4 * move
    ry = 194 + math.cos(walk * 2.0 + 1.0) * 2.0 * move
    if p < 1.0:
        k = math.sin(math.pi * p)
        lx -= 8 * k; ly += 14 * k
        rx += 3 * k; ry += 12 * k

    _draw_arms(s, cx, base, lx, ly, rx, ry)

    # 木质枪托
    pygame.draw.polygon(s, wood_d, [
        (cx - 46, base + 20), (cx + 46, base + 20), (cx + 34, 158), (cx - 22, 158)])
    pygame.draw.polygon(s, wood, [
        (cx - 40, base + 20), (cx + 40, base + 20), (cx + 29, 162), (cx - 18, 162)])
    pygame.draw.line(s, wood_l, (cx - 14, 168), (cx - 28, base + 16), 3)

    # 枪管 / 弹管
    pygame.draw.rect(s, metal_d, (cx - 12, 34, 24, 124))
    pygame.draw.rect(s, metal, (cx - 9, 34, 18, 124))
    pygame.draw.line(s, hi, (cx - 4, 38), (cx - 4, 154), 3)
    pygame.draw.rect(s, metal_d, (cx - 21, 108, 10, 54))
    pygame.draw.rect(s, metal_l, (cx - 19, 110, 6, 50))
    pygame.draw.rect(s, metal_d, (cx - 9, 28, 18, 8))
    pygame.draw.rect(s, metal_l, (cx - 2, 23, 4, 9))

    # 木质泵动护木
    pygame.draw.polygon(s, wood_d, [
        (cx - 28, 112), (cx + 24, 112), (cx + 27, 144), (cx - 31, 144)])
    pygame.draw.polygon(s, wood, [
        (cx - 24, 116), (cx + 20, 116), (cx + 22, 140), (cx - 26, 140)])
    for gy in (122, 130, 138):
        pygame.draw.line(s, wood_d, (cx - 22, gy), (cx + 19, gy), 1)

    # 机匣 / 握把
    pygame.draw.rect(s, metal_d, (cx - 28, 150, 56, 34))
    pygame.draw.rect(s, metal, (cx - 25, 153, 50, 27))
    pygame.draw.line(s, metal_l, (cx - 22, 156), (cx + 22, 156), 2)
    pygame.draw.polygon(s, wood_d, [
        (cx + 14, 172), (cx + 34, 180), (cx + 29, 226), (cx + 8, 214)])
    pygame.draw.polygon(s, wood, [
        (cx + 17, 175), (cx + 31, 182), (cx + 26, 221), (cx + 11, 211)])
    pygame.draw.arc(s, metal_d, (cx - 2, 174, 26, 26), math.pi, math.tau, 3)

    # 换弹：红色霰弹壳推入机匣
    if p < 1.0:
        k = abs(math.sin(math.pi * p))
        sx = cx + 30
        sy = 208 - 46 * k
        pygame.draw.rect(s, (188, 42, 38), (sx, sy, 9, 18))
        pygame.draw.rect(s, (224, 172, 70), (sx, sy + 14, 9, 5))
        pygame.draw.rect(s, (120, 24, 22), (sx, sy, 9, 18), 1)

    _draw_hand(s, lx, ly, cuff_dx=-4)
    _draw_hand(s, rx, ry, cuff_dx=4)
    _flash(s, cx, 22, muzzle, 1.55)
    return s

def _build_weapon(p, muzzle, walk, move, weapon):
    if weapon == 'pistol':
        return _build_pistol(p, muzzle, walk, move)
    if weapon == 'smg':
        return _build_smg(p, muzzle, walk, move)
    if weapon == 'shotgun':
        return _build_shotgun(p, muzzle, walk, move)
    return _build_rifle(p, muzzle, walk, move)

def draw_weapon():
    p = 1.0
    if gs.reloading:
        p = max(0.0, min(1.0, gs.reload_t / gs.reload_dur))
    walk = gs.walk_phase
    move = gs.move_amt
    recoil = max(0.0, min(1.0, gs.recoil))
    switch = max(0.0, min(1.0, gs.weapon_switch_t / 0.28))
    bob_x = math.sin(walk) * 5.0 * move + gs.sway * 0.55 + gs.strafe_amt * 7.0
    bob_y = abs(math.sin(walk)) * 4.2 * move + math.sin(gs.t * 1.6) * 1.3
    dip = math.sin(math.pi * p) * 30.0 if gs.reloading else 0.0
    dip += switch * 46.0
    angle = 14.0 + gs.sway * 0.35 + gs.strafe_amt * 2.5 - recoil * 3.0 - switch * 6.0
    if gs.reloading:
        angle -= math.sin(math.pi * p) * 10.0
    surf = _build_weapon(p, gs.muzzle, walk, move, gs.weapon)
    cfg = {
        'pistol': (0.58, 50, 20),
        'rifle': (0.52, 54, 24),
        'smg': (0.54, 56, 22),
        'shotgun': (0.54, 54, 22),
    }
    scale, ox, oy = cfg.get(gs.weapon, cfg['rifle'])
    rot = pygame.transform.rotozoom(surf, angle, scale)
    rect = rot.get_rect(midbottom=(
        int(W / 2 + ox + bob_x), int(H + oy + bob_y + dip + recoil * 8)))
    canvas.blit(rot, rect)

_red_overlay = None
_vignette_cache = {}

def draw_hurt_flash():
    global _red_overlay
    if gs.hurt_flash > 0:
        if _red_overlay is None:
            _red_overlay = pygame.Surface((W, H))
            _red_overlay.fill((200, 20, 20))
        _red_overlay.set_alpha(int(115 * min(1.0, gs.hurt_flash / 0.35)))
        canvas.blit(_red_overlay, (0, 0))
    if gs.hp < 35 and gs.state == "playing":
        a = int(30 + 22 * (0.5 + 0.5 * math.sin(gs.t * 8.0)))
        bucket = a // 4
        edge = _vignette_cache.get(bucket)
        if edge is None:
            edge = pygame.Surface((W, H), pygame.SRCALPHA)
            aa0 = bucket * 4
            for i in range(10):
                aa = max(0, aa0 - i * 3)
                pygame.draw.rect(edge, (120, 0, 0, aa), (i, i, W - i * 2, H - i * 2), 1)
            if len(_vignette_cache) > 24:
                _vignette_cache.clear()
            _vignette_cache[bucket] = edge
        canvas.blit(edge, (0, 0))

def update_feedback(dt):
    if gs.recoil > 0:
        gs.recoil = max(0.0, gs.recoil - dt * 8.0)
    if gs.weapon_switch_t > 0:
        gs.weapon_switch_t = max(0.0, gs.weapon_switch_t - dt)
    if gs.muzzle > 0:
        gs.muzzle = max(0.0, gs.muzzle - dt)
    if gs.hitmarker > 0:
        gs.hitmarker = max(0.0, gs.hitmarker - dt)
    if gs.empty_flash > 0:
        gs.empty_flash = max(0.0, gs.empty_flash - dt)
    if gs.hurt_flash > 0:
        gs.hurt_flash = max(0.0, gs.hurt_flash - dt)
    if gs.shake_t > 0:
        gs.shake_t = max(0.0, gs.shake_t - dt)
        k = gs.shake_t / 0.9 if gs.shake_t > 0.3 else gs.shake_t / 0.3
        gs.shake_x = int(math.sin(gs.t * 93.0) * gs.shake_pow * k)
        gs.shake_y = int(math.cos(gs.t * 71.0) * gs.shake_pow * 0.6 * k)
    else:
        gs.shake_x = gs.shake_y = 0
    if gs.banner_timer > 0:
        gs.banner_timer = max(0.0, gs.banner_timer - dt)
    if gs.toast_timer > 0:
        gs.toast_timer = max(0.0, gs.toast_timer - dt)
    if gs.fade > 0:
        gs.fade = max(0.0, gs.fade - dt * 1.8)
    if gs.boss is not None:
        target = 1.0 if (gs.boss.awake or gs.boss_defeated) else 0.0
        gs.boss_bar_alpha += (target - gs.boss_bar_alpha) * min(1.0, dt * 5.0)

# ============================ 头像 / HUD ============================
_face_cache = {}
def _star_points(cx, cy, r_out, r_in):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts

def get_face(hp):
    """HUD 人物头像：苏联红军风格（军帽 + 红星 + 红领章）。"""
    key = min(100, (hp // 10) * 10)
    if key in _face_cache:
        return _face_cache[key]
    s = pygame.Surface((64, 64), pygame.SRCALPHA)
    skin = (222, 176, 138)
    # 背景
    pygame.draw.rect(s, (34, 36, 28), (0, 0, 64, 64))
    pygame.draw.rect(s, (24, 26, 20), (0, 0, 64, 6))
    # 军装肩部 / 领口
    pygame.draw.polygon(s, (58, 66, 42), [(2, 64), (62, 64), (54, 50), (32, 45), (10, 50)])
    pygame.draw.polygon(s, (40, 46, 28), [(2, 64), (20, 64), (18, 53), (10, 50)])
    pygame.draw.polygon(s, (40, 46, 28), [(62, 64), (44, 64), (46, 53), (54, 50)])
    # 红领章 + 金扣
    pygame.draw.polygon(s, (158, 36, 36), [(12, 51), (22, 51), (20, 60), (10, 60)])
    pygame.draw.polygon(s, (158, 36, 36), [(52, 51), (42, 51), (44, 60), (54, 60)])
    pygame.draw.line(s, (222, 180, 70), (12, 51), (22, 51), 1)
    pygame.draw.line(s, (222, 180, 70), (42, 51), (52, 51), 1)
    pygame.draw.circle(s, (232, 192, 78), (16, 56), 1)
    pygame.draw.circle(s, (232, 192, 78), (48, 56), 1)
    # 脖子
    pygame.draw.rect(s, (188, 146, 112), (28, 42, 8, 9))
    # 头部
    pygame.draw.circle(s, skin, (32, 32), 17)
    pygame.draw.circle(s, (198, 152, 118), (26, 36), 6)
    pygame.draw.circle(s, skin, (15, 33), 4)
    pygame.draw.circle(s, skin, (49, 33), 4)
    # 军帽（苏军大檐帽）：帽冠
    pygame.draw.polygon(s, (62, 70, 46), [(12, 21), (15, 9), (24, 5), (40, 5), (49, 9), (52, 21)])
    pygame.draw.polygon(s, (82, 92, 62), [(17, 10), (24, 6), (40, 6), (47, 10), (34, 8)])
    # 帽墙 + 红色滚边
    pygame.draw.rect(s, (42, 50, 32), (12, 17, 40, 8))
    pygame.draw.line(s, (196, 44, 44), (12, 17), (51, 17), 1)
    pygame.draw.line(s, (196, 44, 44), (12, 24), (51, 24), 1)
    # 帽檐
    pygame.draw.polygon(s, (22, 24, 20), [(12, 24), (52, 24), (48, 28), (16, 28)])
    # 红星
    pygame.draw.polygon(s, (224, 178, 58), _star_points(32, 17, 6.0, 2.8))
    pygame.draw.polygon(s, (198, 32, 32), _star_points(32, 17, 5.0, 2.3))
    # 眉毛
    pygame.draw.line(s, (74, 54, 40), (20, 30), (28, 29), 2)
    pygame.draw.line(s, (74, 54, 40), (36, 29), (44, 30), 2)
    # 眼睛 / 表情（随血量变化）
    if hp > 60:
        pygame.draw.circle(s, (30, 30, 30), (24, 33), 2)
        pygame.draw.circle(s, (30, 30, 30), (40, 33), 2)
    elif hp > 30:
        pygame.draw.line(s, (30, 30, 30), (20, 33), (28, 33), 2)
        pygame.draw.line(s, (30, 30, 30), (36, 33), (44, 33), 2)
    else:
        for cx in (24, 40):
            pygame.draw.line(s, (30, 30, 30), (cx - 3, 30), (cx + 3, 36), 2)
            pygame.draw.line(s, (30, 30, 30), (cx - 3, 36), (cx + 3, 30), 2)
    # 鼻子 / 嘴
    pygame.draw.line(s, (176, 128, 98), (32, 34), (30, 39), 1)
    if hp > 60:
        pygame.draw.arc(s, (150, 40, 40), (26, 39, 12, 9), math.pi, 2 * math.pi, 2)
    elif hp > 30:
        pygame.draw.line(s, (150, 40, 40), (27, 43), (37, 43), 2)
    else:
        pygame.draw.arc(s, (150, 40, 40), (26, 42, 12, 8), 0, math.pi, 2)
    # 受伤血迹
    if hp < 50:
        pygame.draw.circle(s, (180, 20, 20), (21, 24), 3)
    if hp < 25:
        pygame.draw.circle(s, (180, 20, 20), (44, 27), 4)
        pygame.draw.line(s, (150, 16, 16), (42, 30), (44, 36), 1)
    _face_cache[key] = s
    return s

def _draw_weapon_icon(x, y, weapon):
    """HUD 中的小武器剪影。"""
    metal = (96, 102, 112)
    metal_d = (52, 56, 64)
    wood = (124, 82, 42)
    wood_d = (84, 55, 30)
    if weapon == 'pistol':
        pygame.draw.rect(screen, metal, (x + 10, y + 4, 36, 11))
        pygame.draw.rect(screen, metal_d, (x + 10, y + 15, 9, 7))
        pygame.draw.polygon(screen, wood_d, [
            (x + 14, y + 15), (x + 28, y + 15), (x + 24, y + 36), (x + 12, y + 33)])
        pygame.draw.rect(screen, metal_d, (x + 44, y + 8, 5, 3))
    elif weapon == 'smg':
        pygame.draw.line(screen, metal_d, (x, y + 12), (x + 11, y + 17), 2)
        pygame.draw.line(screen, metal_d, (x, y + 26), (x + 11, y + 21), 2)
        pygame.draw.rect(screen, metal, (x + 10, y + 12, 36, 11))
        pygame.draw.rect(screen, metal_d, (x + 44, y + 15, 20, 4))
        pygame.draw.polygon(screen, metal_d, [
            (x + 22, y + 23), (x + 32, y + 23), (x + 30, y + 38), (x + 22, y + 38)])
        pygame.draw.polygon(screen, wood_d, [
            (x + 36, y + 23), (x + 45, y + 25), (x + 43, y + 34), (x + 34, y + 31)])
    elif weapon == 'shotgun':
        pygame.draw.polygon(screen, wood_d, [
            (x, y + 14), (x + 14, y + 12), (x + 14, y + 27), (x + 1, y + 29)])
        pygame.draw.rect(screen, wood, (x + 13, y + 11, 16, 13))
        pygame.draw.rect(screen, metal, (x + 29, y + 11, 40, 4))
        pygame.draw.rect(screen, metal_d, (x + 29, y + 16, 36, 3))
        pygame.draw.rect(screen, wood, (x + 34, y + 19, 18, 7))
    else:
        pygame.draw.polygon(screen, wood_d, [
            (x, y + 16), (x + 18, y + 12), (x + 18, y + 26), (x + 2, y + 28)])
        pygame.draw.rect(screen, metal, (x + 17, y + 10, 40, 9))
        pygame.draw.rect(screen, metal_d, (x + 55, y + 12, 22, 4))
        pygame.draw.polygon(screen, metal_d, [
            (x + 27, y + 19), (x + 37, y + 19), (x + 35, y + 35), (x + 27, y + 35)])
        pygame.draw.polygon(screen, wood_d, [
            (x + 43, y + 19), (x + 52, y + 21), (x + 50, y + 34), (x + 40, y + 31)])
        pygame.draw.rect(screen, metal_d, (x + 14, y + 6, 8, 4))

_hud_bg = None

def _get_hud_bg():
    global _hud_bg
    if _hud_bg is None:
        _hud_bg = pygame.Surface((WIN_W, HUD_H))
        for i in range(HUD_H):
            k = i / max(1, HUD_H - 1)
            r = int(18 + 16 * (1 - k))
            g = int(19 + 16 * (1 - k))
            b = int(23 + 18 * (1 - k))
            pygame.draw.line(_hud_bg, (r, g, b), (0, i), (WIN_W, i))
    return _hud_bg

def draw_hud():
    y0 = GAME_H
    screen.blit(_get_hud_bg(), (0, y0))
    pygame.draw.line(screen, (150, 118, 54), (0, y0), (WIN_W, y0), 1)
    pygame.draw.line(screen, (8, 8, 10), (0, WIN_H - 2), (WIN_W, WIN_H - 2), 2)

    def panel(rect):
        x, y, w, h = rect
        pygame.draw.rect(screen, (27, 28, 33), rect, border_radius=5)
        pygame.draw.rect(screen, (11, 11, 13), rect, 1, border_radius=5)
        pygame.draw.line(screen, (156, 124, 58), (x + 7, y), (x + w - 8, y), 1)
        pygame.draw.line(screen, (58, 60, 68), (x + 2, y + 1), (x + w - 3, y + 1), 1)
        pygame.draw.line(screen, (8, 8, 10), (x + 2, y + h - 2), (x + w - 3, y + h - 2), 1)

    def label(rect, text, col=(202, 184, 116)):
        screen.blit(FONT_XS.render(text, True, col), (rect.x + 8, rect.y + 3))

    # SCORE
    r = pygame.Rect(10, y0 + 8, 170, HUD_H - 16)
    panel(r)
    label(r, "SCORE")
    screen.blit(FONT_M.render(f"{gs.score:06d}", True, (255, 228, 112)), (r.x + 8, r.y + 22))
    lv_name = gs.level["name"] if gs.level else ""
    screen.blit(FONT_XS.render(lv_name, True, (184, 174, 146)), (r.x + 8, r.y + 62))

    # 头像
    r = pygame.Rect(190, y0 + 8, HUD_H - 16, HUD_H - 16)
    pygame.draw.rect(screen, (120, 28, 28), r.inflate(2, 2), border_radius=4)
    pygame.draw.rect(screen, (18, 10, 10), r, border_radius=3)
    face = get_face(gs.hp)
    screen.blit(pygame.transform.scale(face, (r.w - 6, r.h - 6)), (r.x + 3, r.y + 3))
    pygame.draw.rect(screen, (188, 150, 62), r, 1, border_radius=3)

    # HEALTH
    r = pygame.Rect(300, y0 + 8, 140, HUD_H - 16)
    panel(r)
    label(r, "HEALTH")
    hp_col = (255, 84, 84) if gs.hp < 30 else (255, 182, 100) if gs.hp < 60 else (255, 222, 150)
    screen.blit(FONT_M.render(f"{gs.hp:3d}%", True, hp_col), (r.x + 8, r.y + 22))
    bx, by, bw, bh = r.x + 8, r.y + 63, r.w - 16, 7
    pygame.draw.rect(screen, (18, 10, 10), (bx, by, bw, bh))
    fill = int(bw * max(0, min(100, gs.hp)) / 100)
    if fill > 0:
        bar_col = (210, 50, 44) if gs.hp < 30 else (228, 150, 52) if gs.hp < 60 else (92, 206, 104)
        pygame.draw.rect(screen, bar_col, (bx, by, fill, bh))
        pygame.draw.line(screen, (255, 255, 235), (bx, by), (bx + fill - 1, by), 1)
    for i in range(1, 5):
        sx = bx + bw * i // 5
        pygame.draw.line(screen, (10, 8, 8), (sx, by), (sx, by + bh), 1)
    pygame.draw.rect(screen, (66, 48, 30), (bx, by, bw, bh), 1)

    # AMMO
    r = pygame.Rect(450, y0 + 8, 130, HUD_H - 16)
    panel(r)
    if gs.reloading:
        label(r, "换弹中", (255, 214, 120))
    else:
        label(r, "AMMO")
    mag_col = (255, 92, 84) if gs.mag == 0 else (255, 232, 124)
    if gs.reloading:
        mag_col = (255, 214, 120)
    mag_txt = f"{gs.mag}"
    screen.blit(FONT_M.render(mag_txt, True, mag_col), (r.x + 8, r.y + 20))
    mw = FONT_M.size(mag_txt)[0]
    screen.blit(FONT_S.render(f"/ {gs.ammo}", True, (172, 172, 160)), (r.x + 12 + mw, r.y + 31))
    bx, by, bw, bh = r.x + 8, r.y + 63, r.w - 16, 7
    pygame.draw.rect(screen, (16, 14, 10), (bx, by, bw, bh))
    n = max(1, gs.mag_size)
    if gs.reloading:
        rp = max(0.0, min(1.0, gs.reload_t / gs.reload_dur))
        fill = int(bw * rp)
        if fill > 0:
            pygame.draw.rect(screen, (240, 190, 74), (bx, by, fill, bh))
    else:
        gap = 1
        cw = max(2, (bw - (n - 1) * gap) // n)
        for i in range(n):
            col = (240, 202, 92) if i < gs.mag else (52, 46, 36)
            pygame.draw.rect(screen, col, (bx + i * (cw + gap), by, cw, bh))
    pygame.draw.rect(screen, (78, 62, 34), (bx, by, bw, bh), 1)

    # KEYS
    r = pygame.Rect(590, y0 + 8, 130, HUD_H - 16)
    panel(r)
    label(r, "KEYS")
    slots = [("gold", gs.keys_gold >= 1), ("gold", gs.keys_gold >= 2),
             ("silver", gs.keys_silver >= 1), ("silver", gs.keys_silver >= 2)]
    for i, (kind, owned) in enumerate(slots):
        kx = r.x + 10 + i * 28
        ky = r.y + 34
        pygame.draw.rect(screen, (20, 19, 16), (kx, ky, 24, 24), border_radius=3)
        pygame.draw.rect(screen, (58, 52, 40), (kx, ky, 24, 24), 1, border_radius=3)
        if owned:
            img = KEY_GOLD_IMG if kind == "gold" else KEY_SILVER_IMG
            screen.blit(img, (kx, ky))

    # WEAPON
    r = pygame.Rect(730, y0 + 8, 110, HUD_H - 16)
    panel(r)
    label(r, "WEAPON")
    st = WEAPONS.get(gs.weapon, WEAPONS['rifle'])
    slot = gs.weapons.index(gs.weapon) + 1 if gs.weapon in gs.weapons else 0
    screen.blit(FONT_XS.render(f"{slot}/{len(gs.weapons)}", True, (168, 160, 140)),
                (r.x + r.w - 30, r.y + 3))
    _draw_weapon_icon(r.x + 8, r.y + 20, gs.weapon)
    screen.blit(FONT_XS.render(st['name'], True, (232, 226, 208)), (r.x + 8, r.y + 62))

    # LEVEL
    r = pygame.Rect(850, y0 + 8, 100, HUD_H - 16)
    panel(r)
    label(r, "LEVEL")
    screen.blit(FONT_M.render(f"{gs.level_index + 1}/{len(LEVELS)}", True, (214, 214, 206)), (r.x + 8, r.y + 22))
    pips = len(LEVELS)
    step = min(22.0, (r.w - 24) / max(1, pips - 1))
    start = r.x + (r.w - step * (pips - 1)) / 2
    radius = 5 if pips <= 5 else 3
    for i in range(pips):
        px = int(start + i * step)
        py = r.y + 68
        on = i <= gs.level_index
        pygame.draw.circle(screen, (228, 186, 66) if on else (42, 40, 36), (px, py), radius)
        pygame.draw.circle(screen, (96, 82, 50), (px, py), radius, 1)

    if gs.show_debug:
        draw_input_debug()

def draw_crosshair():
    if gs.state != "playing":
        return
    cx, cy = WIN_W // 2, GAME_H // 2
    st = WEAPONS.get(gs.weapon, WEAPONS['rifle'])
    spread = 4 + int(st['spread'] * 170) + int(gs.recoil * 8 + gs.move_amt * 4)
    col = (240, 200, 90) if gs.reloading else (110, 255, 140)
    if gs.empty_flash > 0 and gs.mag == 0:
        col = (255, 100, 80)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        x1 = cx + dx * spread
        y1 = cy + dy * spread
        x2 = cx + dx * (spread + 7)
        y2 = cy + dy * (spread + 7)
        pygame.draw.line(screen, col, (x1, y1), (x2, y2), 2)
    pygame.draw.circle(screen, col, (cx, cy), 1)

    if gs.reloading:
        rp = max(0.0, min(1.0, gs.reload_t / gs.reload_dur))
        pygame.draw.arc(screen, (240, 200, 90), (cx - 20, cy - 20, 40, 40),
                        math.pi / 2, math.pi / 2 + math.tau * rp, 2)

    if gs.hitmarker > 0:
        k = max(0.0, min(1.0, gs.hitmarker / 0.18))
        hcol = (255, 80, 60) if gs.hit_kill else (255, 245, 220)
        d = 8 + int(4 * (1.0 - k))
        for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            pygame.draw.line(screen, hcol, (cx + sx * 6, cy + sy * 6), (cx + sx * d, cy + sy * d), 2)

_boss_grad = {}

def _boss_gradient(rage):
    surf = _boss_grad.get(rage)
    if surf is None:
        bw, bh = 406, 5
        surf = pygame.Surface((bw, bh))
        for i in range(bw):
            k = i / bw
            col = (255, int(40 + 40 * k), 20) if rage else (220, int(40 + 60 * k), 35)
            pygame.draw.line(surf, col, (i, 0), (i, bh - 1))
        _boss_grad[rage] = surf
    return surf

def draw_boss_bar():
    b = gs.boss
    if b is None or gs.boss_bar_alpha <= 0.02:
        return
    if gs.state == "win":
        return
    a = int(255 * gs.boss_bar_alpha)
    w, h = 430, 56
    x = (WIN_W - w) // 2
    y = 10
    panel = pygame.Surface((w, h), pygame.SRCALPHA)
    panel.fill((8, 4, 6, int(190 * gs.boss_bar_alpha)))
    pygame.draw.rect(panel, (160, 120, 50, a), (0, 0, w, h), 2)
    rage = b.phase >= 3 and b.alive
    if rage:
        pr = int(2 + 2 * (0.5 + 0.5 * math.sin(gs.t * 9.0)))
        pygame.draw.rect(panel, (220, 50, 40, a), (0, 0, w, h), pr)
    screen.blit(panel, (x, y))

    label = FONT_M.render("Chiang Kai Shek", True, (255, 220, 150))
    screen.blit(label, (x + 12, y + 4))
    phase_txt = FONT_XS.render(f"最终 BOSS  ·  阶段 {b.phase}", True, (230, 190, 120) if not rage else (255, 120, 100))
    tw = phase_txt.get_width()
    screen.blit(phase_txt, (x + w - tw - 12, y + 11))

    bx, by, bw, bh = x + 12, y + 41, w - 24, 7
    pygame.draw.rect(screen, (30, 8, 8), (bx, by, bw, bh))
    ratio = max(0.0, min(1.0, b.hp / max(1, b.max_hp)))
    fill = int(bw * ratio)
    if fill > 0:
        screen.blit(_boss_gradient(rage), (bx, by + 1), (0, 0, fill, 5))
    for i in range(1, 10):
        mx = bx + bw * i // 10
        pygame.draw.line(screen, (20, 6, 6), (mx, by), (mx, by + bh))
    pygame.draw.rect(screen, (220, 180, 70), (bx, by, bw, bh), 1)

# ============================ 小地图 ============================
_mm_cache = {'surf': None, 't': -1e9, 'level': -1}

def draw_minimap():
    """局部旋转小地图：玩家始终在中心，朝向始终朝上。"""
    if not gs.show_map or gs.state == "win":
        return
    rad = 10
    cell = 8
    content = rad * 2 * cell
    pad = 6
    header = 20
    mw = content + pad * 2
    mh = content + header + pad
    x0 = WIN_W - mw - 12
    y0 = 12

    # 约 30Hz 刷新，避免每帧重建 + 旋转整张小地图
    cache = _mm_cache
    if (cache['surf'] is not None and cache['level'] == gs.level_index
            and 0.0 <= gs.t - cache['t'] < 0.033):
        screen.blit(cache['surf'], (x0, y0))
        return

    panel = pygame.Surface((mw, mh), pygame.SRCALPHA)
    panel.fill((5, 9, 14, 205))
    title = FONT_XS.render("地图  [M]   ↑ 前", True, (210, 190, 130))
    panel.blit(title, (pad, 3))

    wall_colors = {
        '#': (62, 66, 76), 'B': (46, 62, 100), 'W': (92, 60, 36),
        'H': (56, 92, 155), 'G': (150, 110, 48), 'M': (86, 90, 100),
        'D': (205, 172, 62), '1': (235, 195, 60), '2': (200, 205, 222),
    }
    item_colors = {
        'medkit': (90, 230, 120), 'ammo': (240, 210, 70),
        'treasure': (255, 185, 60), 'goldkey': (255, 225, 80),
        'silverkey': (215, 220, 235), 'smg': (120, 230, 255),
        'shotgun': (120, 230, 255),
    }

    # 先在未旋转的局部地图上绘制（世界北朝上），玩家位于正中心
    loc = pygame.Surface((content, content))
    loc.fill((15, 21, 28))
    cxp = cyp = content / 2.0
    minx = max(0, int(gs.posX) - rad - 1)
    maxx = min(MAP_W, int(gs.posX) + rad + 2)
    miny = max(0, int(gs.posY) - rad - 1)
    maxy = min(MAP_H, int(gs.posY) + rad + 2)
    for y in range(miny, maxy):
        for x in range(minx, maxx):
            dx = x + 0.5 - gs.posX
            dy = y + 0.5 - gs.posY
            if abs(dx) > rad + 1.0 or abs(dy) > rad + 1.0:
                continue
            px = cxp + dx * cell
            py = cyp + dy * cell
            c = grid[y][x]
            if c in wall_colors:
                col = wall_colors[c]
            elif c == 'd':
                col = (78, 74, 64)
            else:
                col = (23, 31, 39)
            pygame.draw.rect(loc, col, (int(px - cell / 2), int(py - cell / 2), cell, cell))
            if c in ITEM_MAP:
                ic = item_colors.get(ITEM_MAP[c], (215, 220, 235))
                pygame.draw.circle(loc, ic, (int(px), int(py)), max(2, cell // 3))

    for e in gs.enemies:
        if not e.alive:
            continue
        dx = e.x - gs.posX
        dy = e.y - gs.posY
        if abs(dx) > rad + 1.0 or abs(dy) > rad + 1.0:
            continue
        ex = int(cxp + dx * cell)
        ey = int(cyp + dy * cell)
        if e.kind == 'boss':
            r = max(3, cell // 2) + int(1.5 + 1.5 * math.sin(gs.t * 8))
            pygame.draw.circle(loc, (255, 60, 40), (ex, ey), r)
            pygame.draw.circle(loc, (255, 190, 80), (ex, ey), max(1, r - 2), 1)
        else:
            pygame.draw.circle(loc, (235, 70, 60), (ex, ey), max(2, cell // 3))

    # 旋转局部地图，使玩家朝向前方（屏幕上方）
    theta = math.atan2(gs.dirY, gs.dirX)
    rot = pygame.transform.rotate(loc, math.degrees(theta) + 90.0)
    view = pygame.Surface((content, content))
    view.fill((8, 12, 18))
    view.blit(rot, rot.get_rect(center=(content // 2, content // 2)))

    # 玩家箭头固定在中心，始终朝上
    cx = cy = content // 2
    ln = max(8, cell * 1.2)
    wd = max(5, cell * 0.68)
    pts = [(cx, cy - ln), (cx - wd, cy + ln * 0.62), (cx + wd, cy + ln * 0.62)]
    pygame.draw.polygon(view, (110, 255, 140), pts)
    pygame.draw.polygon(view, (25, 80, 40), pts, 1)
    pygame.draw.circle(view, (225, 255, 235), (cx, cy), 1)

    panel.blit(view, (pad, header))
    pygame.draw.rect(panel, (108, 94, 58, 220), (pad - 1, header - 1, content + 2, content + 2), 1)
    pygame.draw.rect(panel, (120, 105, 65, 220), (0, 0, mw, mh), 2)
    cache['surf'] = panel
    cache['t'] = gs.t
    cache['level'] = gs.level_index
    screen.blit(panel, (x0, y0))

def draw_input_debug():
    keys = pygame.key.get_pressed()
    def chk(k):
        return keys[k] or held_keys.get(k, False)
    parts = []
    for k, label in ((pygame.K_w, 'W'), (pygame.K_a, 'A'), (pygame.K_s, 'S'), (pygame.K_d, 'D'),
                     (pygame.K_UP, '↑'), (pygame.K_DOWN, '↓'), (pygame.K_LEFT, '←'),
                     (pygame.K_RIGHT, '→'), (pygame.K_SPACE, '空格'), (pygame.K_e, 'E')):
        if chk(k):
            parts.append(label)
    text = "输入: " + (" ".join(parts) if parts else "（无）")
    col = (255, 255, 120) if parts else (170, 170, 150)
    surf = FONT_S.render(text, True, col)
    bg = pygame.Surface((surf.get_width() + 16, surf.get_height() + 6), pygame.SRCALPHA)
    bg.fill((0, 0, 0, 160))
    x = (WIN_W - bg.get_width()) // 2
    y = 74 if (gs.boss is not None and gs.boss_bar_alpha > 0.1) else 6
    screen.blit(bg, (x, y))
    screen.blit(surf, (x + 8, y + 3))

def draw_banner():
    if gs.banner_timer <= 0:
        return
    t = gs.banner_timer
    elapsed = 3.4 - t
    a = 255.0
    if elapsed < 0.5:
        a = 255 * elapsed / 0.5
    if t < 0.75:
        a = min(a, 255 * t / 0.75)
    a = max(0, min(255, int(a)))
    title = FONT_L.render(gs.banner_title, True, (255, 220, 150))
    sub = FONT_S.render(gs.banner_sub, True, (225, 215, 190))
    bw = max(title.get_width(), sub.get_width()) + 90
    bh = title.get_height() + sub.get_height() + 34
    panel = pygame.Surface((bw, bh), pygame.SRCALPHA)
    panel.fill((8, 6, 5, int(190 * a / 255)))
    pygame.draw.line(panel, (220, 175, 70, a), (12, 7), (bw - 12, 7), 2)
    pygame.draw.line(panel, (150, 110, 50, a), (40, bh - 6), (bw - 40, bh - 6), 1)
    title.set_alpha(a)
    sub.set_alpha(a)
    panel.blit(title, ((bw - title.get_width()) // 2, 14))
    panel.blit(sub, ((bw - sub.get_width()) // 2, 14 + title.get_height() + 2))
    screen.blit(panel, ((WIN_W - bw) // 2, 92))

def draw_toast():
    if gs.state == "win":
        return
    if gs.toast_timer <= 0 or not gs.toast_text:
        return
    t = gs.toast_timer
    a = 255 if t > 0.4 else int(255 * t / 0.4)
    surf = FONT_M.render(gs.toast_text, True, gs.toast_color)
    bg = pygame.Surface((surf.get_width() + 30, surf.get_height() + 12), pygame.SRCALPHA)
    bg.fill((0, 0, 0, int(175 * a / 255)))
    pygame.draw.rect(bg, (*gs.toast_color, a), (0, 0, bg.get_width(), bg.get_height()), 1)
    surf.set_alpha(a)
    x = (WIN_W - bg.get_width()) // 2
    y = GAME_H - 76
    screen.blit(bg, (x, y))
    screen.blit(surf, (x + 15, y + 6))

# ============================ 游戏画面组合 ============================
def draw_game():
    render_world()
    render_sprites()
    draw_weapon()
    draw_hurt_flash()

    screen.fill((8, 8, 10))
    scaled = pygame.transform.scale(canvas, (WIN_W, GAME_H))
    screen.blit(scaled, (gs.shake_x, gs.shake_y))

    if gs.fade > 0:
        fv = pygame.Surface((WIN_W, GAME_H), pygame.SRCALPHA)
        fv.fill((0, 0, 0, int(255 * min(1.0, gs.fade))))
        screen.blit(fv, (0, 0))

    draw_minimap()
    draw_boss_bar()
    draw_banner()
    draw_toast()
    draw_hud()
    draw_crosshair()
