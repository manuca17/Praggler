import numpy as np
import win32gui, win32ui, win32con, win32api
import cv2 as cv
import os
import threading
import time
import pydirectinput

WINDOW_NAME    = "MKMT2 - De Volta ao Passado"
CFG_FILE       = "./yolov4-tiny/yolov4-tiny-custom.cfg"
WEIGHTS_FILE   = "./yolov4-tiny-custom_last.weights"
NAMES_FILE     = "./yolov4-tiny/obj.names"

# Nomes das classes (têm de bater certo com obj.names)
CLS_PRAGA    = "praga"     # alvo principal — dá dinheiro
CLS_OVO      = "ovo"       # serve para detetar se estamos presos
CLS_PGRANDE  = "pgrande"   # alvo de reserva quando não há pragas

# Confiança mínima POR CLASSE. O ovo teve poucos exemplos ZZZZZno treino e sai com
# confiança mais baixa, por isso tem um limiar menor para ainda ser detetado.
CONF_BY_CLASS = {
    CLS_PRAGA:   0.50,
    CLS_PGRANDE: 0.50,
    CLS_OVO:     0.25,  
}
# Limiar base (o mais baixo de todos) — usado na recolha inicial e no NMS.
CONFIDENCE = min(CONF_BY_CLASS.values())

# Raio (px) à volta do centro/personagem. Se houver um ovo dentro deste raio,
# consideramos que estamos presos e matamos o ovo primeiro.
STUCK_RADIUS = 45

# ── Teleport para praga (saltar obstáculos) ──
# Depois de clicar numa praga, se passados TELEPORT_CHECK_DELAY segundos a praga
# não se tiver aproximado do centro pelo menos APPROACH_MARGIN px, usamos uma
# skill de teleport (teclas em TELEPORT_KEYS, alternadas) para saltar para ela.
TELEPORT_CHECK_DELAY = 4.0
APPROACH_MARGIN      = 30
TELEPORT_KEYS        = ['3', '4']

# Desvio vertical do clique (px). Positivo = clica mais abaixo do centro do alvo.
CLICK_Y_OFFSET = 10

# Intervalo entre cliques automáticos (segundos)
CLICK_DELAY    = 5

# Intervalo entre pressionamentos do Z (segundos) — quanto menor, mais rápido
Z_DELAY        = 0.1

# Intervalo entre ciclos de skills (segundos) — 600 = 10 minutos
SKILL_INTERVAL = 600

VK_F6 = win32con.VK_F6  # toggle auto-click
VK_F7 = win32con.VK_F7  # toggle Z spam


# ── Captura ──────────────────────────────────────────────────────────────────

class WindowCapture:
    def __init__(self, window_name):
        self.hwnd = win32gui.FindWindow(None, window_name)
        if not self.hwnd:
            raise Exception(f"Janela nao encontrada: {window_name}")

        rect = win32gui.GetWindowRect(self.hwnd)
        self.window_x = rect[0]
        self.window_y = rect[1]
        self.w  = rect[2] - rect[0] - 16
        self.h  = rect[3] - rect[1] - 38
        self.cx = 8
        self.cy = 30

        self.screenshot = None
        self.lock    = threading.Lock()
        self.running = False

    def _capture_loop(self):
        while self.running:
            wDC   = win32gui.GetWindowDC(self.hwnd)
            dcObj = win32ui.CreateDCFromHandle(wDC)
            cDC   = dcObj.CreateCompatibleDC()
            bmp   = win32ui.CreateBitmap()
            bmp.CreateCompatibleBitmap(dcObj, self.w, self.h)
            cDC.SelectObject(bmp)
            cDC.BitBlt((0, 0), (self.w, self.h), dcObj, (self.cx, self.cy), win32con.SRCCOPY)
            arr = np.frombuffer(bmp.GetBitmapBits(True), dtype='uint8').copy()
            arr.shape = (self.h, self.w, 4)
            dcObj.DeleteDC(); cDC.DeleteDC()
            win32gui.ReleaseDC(self.hwnd, wDC)
            win32gui.DeleteObject(bmp.GetHandle())
            with self.lock:
                self.screenshot = np.ascontiguousarray(arr[..., :3])

    def start(self):
        self.running = True
        threading.Thread(target=self._capture_loop, daemon=True).start()

    def stop(self):
        self.running = False

    def get_frame(self):
        with self.lock:
            return self.screenshot.copy() if self.screenshot is not None else None

    def get_size(self):
        return (self.w, self.h)

    def to_screen(self, x, y):
        """Converte coordenadas da captura para coordenadas do écran."""
        return (self.window_x + self.cx + x,
                self.window_y + self.cy + y)


# ── Deteção ───────────────────────────────────────────────────────────────────

class YoloDetector:
    def __init__(self, img_size, cfg, weights, names):
        self.W, self.H = img_size
        self.net = cv.dnn.readNetFromDarknet(cfg, weights)
        self.net.setPreferableBackend(cv.dnn.DNN_BACKEND_OPENCV)
        self.ln = [self.net.getLayerNames()[i - 1] for i in self.net.getUnconnectedOutLayers()]

        with open(names, 'r') as f:
            self.classes = [l.strip() for l in f.readlines()]

        np.random.seed(42)
        self.colors = [(0,0,255),(0,255,0),(255,0,0),(255,255,0),(255,0,255),(0,255,255)]

    def detect(self, img):
        blob = cv.dnn.blobFromImage(img, 1/255.0, (416, 416), swapRB=True, crop=False)
        self.net.setInput(blob)
        outputs = np.vstack(self.net.forward(self.ln))

        boxes, confidences, class_ids = [], [], []
        for out in outputs:
            scores = out[5:]
            cid    = np.argmax(scores)
            conf   = scores[cid]
            if conf > CONFIDENCE:
                x, y, w, h = out[:4] * np.array([self.W, self.H, self.W, self.H])
                p0 = int(x - w // 2), int(y - h // 2)
                boxes.append([*p0, int(w), int(h)])
                confidences.append(float(conf))
                class_ids.append(cid)

        indices = cv.dnn.NMSBoxes(boxes, confidences, CONFIDENCE, CONFIDENCE - 0.1)
        results = []
        if len(indices) > 0:
            for i in indices.flatten():
                name = self.classes[class_ids[i]]
                # aplica o limiar especifico desta classe
                if confidences[i] < CONF_BY_CLASS.get(name, CONFIDENCE):
                    continue
                x, y, w, h = boxes[i]
                results.append({'x': x, 'y': y, 'w': w, 'h': h,
                                 'class': class_ids[i],
                                 'class_name': name,
                                 'confidence': confidences[i]})
                color = self.colors[class_ids[i] % len(self.colors)]
                cv.rectangle(img, (x, y), (x + w, y + h), color, 2)
                label = f"{name} {confidences[i]:.2f}"
                cv.putText(img, label, (x, y - 10), cv.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        return results
# ── Ações ─────────────────────────────────────────────────────────────────────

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


def _mob_center(r):
    return r['x'] + r['w'] // 2, r['y'] + r['h'] // 2


def _dist(x1, y1, x2, y2):
    return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5


def _nearest(mobs, char_x, char_y):
    """Devolve o mob mais próximo do centro (personagem)."""
    if not mobs:
        return None
    return min(mobs, key=lambda r: _dist(char_x, char_y, *_mob_center(r)))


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
                  if _dist(char_x, char_y, *_mob_center(r)) <= STUCK_RADIUS]
    if ovos_perto:
        return _nearest(ovos_perto, char_x, char_y), "preso-ovo"

    # 2. Foco principal: pragas
    if pragas:
        return _nearest(pragas, char_x, char_y), "praga"

    # 3. Sem pragas: ataca a pgrande
    if pgrandes:
        return _nearest(pgrandes, char_x, char_y), "pgrande"

    return None, "idle"


# ── Main ──────────────────────────────────────────────────────────────────────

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
                praga_click_dist = _dist(char_x, char_y, cx, cy)
            else:
                praga_click_dist = None

        # ── teleport: se 4s após clicar a praga não se aproximou, salta para ela ──
        if (auto_click and praga_click_dist is not None
                and (time.time() - praga_click_time) >= TELEPORT_CHECK_DELAY):
            pragas_now = [r for r in results if r['class_name'] == CLS_PRAGA]
            if pragas_now:
                nearest   = _nearest(pragas_now, char_x, char_y)
                now_dist  = _dist(char_x, char_y, *_mob_center(nearest))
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
