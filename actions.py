"""Ações de input (rato/teclado), loops de skills e escolha de alvo."""
import time
import win32api, win32con
import pydirectinput

from config import (CLS_PRAGA, CLS_OVO, CLS_PGRANDE,
                    STUCK_RADIUS, Z_DELAY, SKILL_INTERVAL)


# ── Input ──────────────────────────────────────────────────────────────────────

def left_click(screen_x, screen_y):
    # Clamp to virtual screen bounds (handles multi-monitor and off-screen windows)
    vx = win32api.GetSystemMetrics(76)   # SM_XVIRTUALSCREEN
    vy = win32api.GetSystemMetrics(77)   # SM_YVIRTUALSCREEN
    vw = win32api.GetSystemMetrics(78)   # SM_CXVIRTUALSCREEN
    vh = win32api.GetSystemMetrics(79)   # SM_CYVIRTUALSCREEN
    screen_x = max(vx, min(screen_x, vx + vw - 1))
    screen_y = max(vy, min(screen_y, vy + vh - 1))
    win32api.SetCursorPos((screen_x, screen_y))
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, screen_x, screen_y, 0, 0)
    time.sleep(0.03)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP,   screen_x, screen_y, 0, 0)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, screen_x, screen_y, 0, 0)
    time.sleep(0.03)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP,   screen_x, screen_y, 0, 0)


def z_spam_loop(state):
    """Corre em thread separada. Carrega Z continuamente enquanto state['active']."""
    while state['running']:
        if state['active']:
            pydirectinput.keyDown('z')
            time.sleep(Z_DELAY)
            pydirectinput.keyUp('z')
        else:
            time.sleep(0.05)


def skill_loop(state):
    """Segura Alt e pressiona 2, 3, 4, F1, F2 a cada SKILL_INTERVAL segundos."""
    KEYS = ['2', '3', '4', 'f1', 'f2']
    while state['running']:
        for _ in range(int(SKILL_INTERVAL / 0.1)):
            if not state['running']:
                return
            time.sleep(0.1)
        if not state['running']:
            return
        print("[SKILL] A pressionar: Alt+2, Alt+3, Alt+4, Alt+F1, Alt+F2")
        pydirectinput.keyDown('alt')
        for k in KEYS:
            pydirectinput.press(k)
            time.sleep(0.15)
        pydirectinput.keyUp('alt')


# ── Geometria / escolha de alvo ────────────────────────────────────────────────

def mob_center(r):
    return r['x'] + r['w'] // 2, r['y'] + r['h'] // 2


def dist(x1, y1, x2, y2):
    return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5


def nearest(mobs, char_x, char_y):
    """Devolve o mob mais próximo do centro (personagem)."""
    if not mobs:
        return None
    return min(mobs, key=lambda r: dist(char_x, char_y, *mob_center(r)))


def pick_target(results, screen_w, screen_h):
    """Escolhe o alvo segundo a prioridade:
      1. Preso nos ovos  → se houver um ovo dentro de STUCK_RADIUS do centro, mata-o.
      2. Há pragas        → mata a praga mais próxima (foco principal, dá dinheiro).
      3. Só ovos/pgrande  → ataca a pgrande até aparecerem novas pragas.
    Devolve (target, mode) onde mode descreve o que estamos a fazer.
    """
    if not results:
        return None, "idle"

    char_x, char_y = screen_w // 2, screen_h // 2

    pragas   = [r for r in results if r['class_name'] == CLS_PRAGA]
    ovos     = [r for r in results if r['class_name'] == CLS_OVO]
    pgrandes = [r for r in results if r['class_name'] == CLS_PGRANDE]

    # 1. Estamos presos nos ovos? (ovo colado ao personagem)
    ovos_perto = [r for r in ovos
                  if dist(char_x, char_y, *mob_center(r)) <= STUCK_RADIUS]
    if ovos_perto:
        return nearest(ovos_perto, char_x, char_y), "preso-ovo"

    # 2. Foco principal: pragas
    if pragas:
        return nearest(pragas, char_x, char_y), "praga"

    # 3. Sem pragas: ataca a pgrande
    if pgrandes:
        return nearest(pgrandes, char_x, char_y), "pgrande"

    return None, "idle"
