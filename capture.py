"""Captura contínua da janela do jogo via Win32, numa thread dedicada."""
import threading
import numpy as np
import win32gui, win32ui, win32con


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
