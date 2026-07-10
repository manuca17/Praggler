"""Diagnóstico: mostra a confiança máxima de CADA classe (sem filtro de 0.5).
Corre com a janela do jogo aberta e com pragas/ovos/pgrande visíveis no ecrã.
Faz Ctrl+C para parar."""
import time
import numpy as np
import cv2 as cv

from config import WINDOW_NAME, CFG_FILE, WEIGHTS_FILE, NAMES_FILE
from capture import WindowCapture

wincap = WindowCapture(WINDOW_NAME)
wincap.start()

with open(NAMES_FILE) as f:
    classes = [l.strip() for l in f if l.strip()]
print("Classes (ordem do obj.names):", classes)

net = cv.dnn.readNetFromDarknet(CFG_FILE, WEIGHTS_FILE)
net.setPreferableBackend(cv.dnn.DNN_BACKEND_OPENCV)
ln = [net.getLayerNames()[i - 1] for i in net.getUnconnectedOutLayers()]

print("A analisar... (Ctrl+C para parar)\n")
try:
    while True:
        img = wincap.get_frame()
        if img is None:
            time.sleep(0.1)
            continue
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
    wincap.stop()
