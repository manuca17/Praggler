"""Praggler — ponto de entrada. Junta captura, deteção e ações no loop principal."""
import os
import time
import threading
import cv2 as cv
import win32api

from config import (WINDOW_NAME, CFG_FILE, WEIGHTS_FILE, NAMES_FILE,
                    STUCK_RADIUS, CLICK_DELAY, CLICK_Y_OFFSET,
                    TELEPORT_CHECK_DELAY, APPROACH_MARGIN, TELEPORT_KEYS,
                    SKILL_INTERVAL, VK_F6, VK_F7, CLS_PRAGA)
from capture import WindowCapture
from detection import YoloDetector
from actions import (left_click, z_spam_loop, skill_loop, pick_target,
                     mob_center, dist, nearest)
import pydirectinput


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    print(f"A conectar: {WINDOW_NAME}")
    wincap = WindowCapture(WINDOW_NAME)
    print(f"Janela: {wincap.get_size()}")

    print("A carregar YOLO...")
    detector = YoloDetector(wincap.get_size(), CFG_FILE, WEIGHTS_FILE, NAMES_FILE)
    print("Pronto.")
    print("  F6 — toggle auto-click    F7 — toggle Z spam    Q — sair")
    print(f"  Skills (Alt+2,3,4,F1,F2) a cada {SKILL_INTERVAL//60} minutos — sempre ativas")

    wincap.start()

    z_state = {'active': False, 'running': True}
    threading.Thread(target=z_spam_loop, args=(z_state,), daemon=True).start()

    skill_state = {'running': True}
    threading.Thread(target=skill_loop, args=(skill_state,), daemon=True).start()

    auto_click   = False
    last_click   = 0
    skill_start  = time.time()
    fps_counter  = 0
    fps_start    = time.time()
    fps_display  = 0.0

    # estado do teleport: distância da praga ao centro no momento do clique
    praga_click_time = 0
    praga_click_dist = None
    teleport_idx     = 0

    while True:
        # ── toggle F6 / F7 ──
        if win32api.GetAsyncKeyState(VK_F6) & 0x0001:
            auto_click = not auto_click
            print(f"Auto-click: {'ON' if auto_click else 'OFF'}")

        if win32api.GetAsyncKeyState(VK_F7) & 0x0001:
            z_state['active'] = not z_state['active']
            print(f"Z spam: {'ON' if z_state['active'] else 'OFF'}")

        img = wincap.get_frame()
        if img is None:
            continue

        results        = detector.detect(img)
        target, mode   = pick_target(results, wincap.w, wincap.h)

        # marca o raio de "preso" à volta do personagem (centro)
        char_x, char_y = wincap.w // 2, wincap.h // 2
        cv.circle(img, (char_x, char_y), STUCK_RADIUS, (255, 0, 0), 1)

        # ── auto-click ──
        if auto_click and target and (time.time() - last_click) >= CLICK_DELAY:
            cx = target['x'] + target['w'] // 2
            cy = target['y'] + target['h'] // 2 + CLICK_Y_OFFSET
            sx, sy = wincap.to_screen(cx, cy)
            left_click(sx, sy)
            last_click = time.time()
            # marca o alvo com círculo amarelo
            cv.circle(img, (cx, cy), 8, (0, 255, 255), 2)
            cv.putText(img, mode, (cx + 10, cy),
                       cv.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            # arma a verificação de teleport só quando clicamos numa praga
            if mode == "praga":
                praga_click_time = time.time()
                praga_click_dist = dist(char_x, char_y, cx, cy)
            else:
                praga_click_dist = None

        # ── teleport: se 4s após clicar a praga não se aproximou, salta para ela ──
        if (auto_click and praga_click_dist is not None
                and (time.time() - praga_click_time) >= TELEPORT_CHECK_DELAY):
            pragas_now = [r for r in results if r['class_name'] == CLS_PRAGA]
            if pragas_now:
                alvo      = nearest(pragas_now, char_x, char_y)
                now_dist  = dist(char_x, char_y, *mob_center(alvo))
                if now_dist > praga_click_dist - APPROACH_MARGIN:
                    key = TELEPORT_KEYS[teleport_idx % len(TELEPORT_KEYS)]
                    teleport_idx += 1
                    pydirectinput.press(key)
                    print(f"[TELEPORT] Preso! skill '{key}'  "
                          f"(dist {now_dist:.0f} >= {praga_click_dist:.0f}-{APPROACH_MARGIN})")
            praga_click_dist = None  # rearma só no próximo clique de praga

        # ── FPS ──
        fps_counter += 1
        elapsed = time.time() - fps_start
        if elapsed >= 1.0:
            fps_display = fps_counter / elapsed
            fps_counter = 0
            fps_start   = time.time()

        # ── HUD ──
        skill_elapsed = time.time() - skill_start
        if skill_elapsed >= SKILL_INTERVAL:
            skill_start = time.time()
            skill_elapsed = 0.0
        skill_remaining = int(SKILL_INTERVAL - skill_elapsed)
        hud_lines = [
            f"FPS: {fps_display:.1f}",
            f"F6 Auto-click: {'ON' if auto_click else 'OFF'}",
            f"F7 Z spam:     {'ON' if z_state['active'] else 'OFF'}",
            f"Skills (Alt+2,3,4,F1,F2) em: {skill_remaining//60:02d}:{skill_remaining%60:02d}",
            f"Modo: {mode}",
        ]
        for i, line in enumerate(hud_lines):
            cv.putText(img, line, (10, 25 + i * 22),
                       cv.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        cv.imshow("YOLO Detector", img)
        if cv.waitKey(1) == ord('q'):
            break

    z_state['running'] = False
    skill_state['running'] = False
    wincap.stop()
    cv.destroyAllWindows()
    print("Terminado.")


if __name__ == "__main__":
    main()
