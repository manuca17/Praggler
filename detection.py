"""Deteção de alvos com YOLOv4-tiny através do OpenCV DNN."""
import numpy as np
import cv2 as cv

from config import CONFIDENCE, CONF_BY_CLASS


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
