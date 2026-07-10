"""Diagnóstico: mostra a confiança máxima de CADA classe (sem filtro de 0.5).
Corre com a janela do jogo aberta e com pragas/ovos/pgrande visíveis no ecrã.
Faz Ctrl+C para parar."""
import numpy as np
import win32gui, win32ui, win32con
import cv2 as cv
import time

WINDOW_NAME  = "MKMT2 - De Volta ao Passado"
CFG_FILE     = "./yolov4-tiny/yolov4-tiny-custom.cfg"
WEIGHTS_FILE = "./yolov4-tiny-custom_last.weights"
NAMES_FILE   = "./yolov4-tiny/obj.names"

hwnd = win32gui.FindWindow(None, WINDOW_NAME)
if not hwnd:
    raise SystemExit(f"Janela nao encontrada: {WINDOW_NAME}")

rect = win32gui.GetWindowRect(hwnd)
W = rect[2] - rect[0] - 16
H = rect[3] - rect[1] - 38
CX, CY = 8, 30


def grab():
    wDC   = win32gui.GetWindowDC(hwnd)
    dcObj = win32ui.CreateDCFromHandle(wDC)
    cDC   = dcObj.CreateCompatibleDC()
    bmp   = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(dcObj, W, H)
    cDC.SelectObject(bmp)
    cDC.BitBlt((0, 0), (W, H), dcObj, (CX, CY), win32con.SRCCOPY)
    arr = np.frombuffer(bmp.GetBitmapBits(True), dtype='uint8').copy()
    arr.shape = (H, W, 4)
    dcObj.DeleteDC(); cDC.DeleteDC()
    win32gui.ReleaseDC(hwnd, wDC)
    win32gui.DeleteObject(bmp.GetHandle())
    return np.ascontiguousarray(arr[..., :3])


with open(NAMES_FILE) as f:
    classes = [l.strip() for l in f if l.strip()]
print("Classes (ordem do obj.names):", classes)

net = cv.dnn.readNetFromDarknet(CFG_FILE, WEIGHTS_FILE)
net.setPreferableBackend(cv.dnn.DNN_BACKEND_OPENCV)
ln = [net.getLayerNames()[i - 1] for i in net.getUnconnectedOutLayers()]

print("A analisar... (Ctrl+C para parar)\n")
try:
    while True:
        img = grab()
        blob = cv.dnn.blobFromImage(img, 1/255.0, (416, 416), swapRB=True, crop=False)
        net.setInput(blob)
        outputs = np.vstack(net.forward(ln))

        scores_all = outputs[:, 5:]                 # (N, num_classes)
        max_conf   = scores_all.max(axis=0)         # melhor confianca por classe
        # contagem de deteções acima de varios thresholds, por classe
        cid   = np.argmax(scores_all, axis=1)
        conf  = scores_all[np.arange(len(scores_all)), cid]

        line = []
        for i, name in enumerate(classes):
            best = max_conf[i]
            n05  = int(((cid == i) & (conf > 0.5)).sum())
            n025 = int(((cid == i) & (conf > 0.25)).sum())
            line.append(f"{name:>8}: max={best:.2f}  >0.5={n05}  >0.25={n025}")
        print("  |  ".join(line))
        time.sleep(0.5)
except KeyboardInterrupt:
    print("\nParado.")
