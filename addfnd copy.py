import cv2
import numpy as np
import pyautogui
import time
import threading
import tkinter as tk
from tkinter import ttk
import sys
import random


# ───────────────────────────────────────
#  SETTINGS – tune these
# ───────────────────────────────────────
TEMPLATE_PATH     = 'add_friend.png'
CONFIDENCE        = 0.62
SCAN_INTERVAL     = 0.25       # smaller = faster detection, but more CPU


# min seconds between clicks 
MIN_COOLDOWN = random.uniform(0.3, 0.6)
SAME_BUTTON_IGNORE_TIME = 5.0
POSITION_TOLERANCE = (60, 35)  # how close positions must be to be "same button"

HUMAN_MOVE_DURATION = 0.12
POST_CLICK_EXTRA    = 0.2

# ───────────────────────────────────────
#  GUI + Logic
# ───────────────────────────────────────
class AutoFriendClicker:
    def __init__(self, root):
        self.root = root
        self.root.title("Add Friend Auto-Clicker")
        self.root.geometry("420x220")
        self.root.resizable(False, False)

        self.running = False
        self.click_count = 0
        self.last_click_time = 0.0
        self.last_clicked_pos = None
        self.lock = threading.Lock()

        # ── GUI elements ──
        main_frame = ttk.Frame(root, padding="15 10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text="Add Friend Auto-Clicker", font=("Helvetica", 14, "bold")).pack(pady=(0,12))

        self.count_label = ttk.Label(main_frame, text="Clicks: 0", font=("Helvetica", 16))
        self.count_label.pack(pady=6)

        self.status_label = ttk.Label(main_frame, text="Ready – press Start", font=("Consolas", 10), foreground="gray")
        self.status_label.pack(pady=8)

        # ── Load template early ──
        self.template = cv2.imread(TEMPLATE_PATH, cv2.IMREAD_COLOR)
        if self.template is None:
            self.show_error(f"Cannot load template: {TEMPLATE_PATH}")
            sys.exit(1)
        self.h, self.w = self.template.shape[:2]

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=10)

        self.start_btn = ttk.Button(btn_frame, text="Start", command=self.start, width=10)
        self.start_btn.grid(row=0, column=0, padx=8)

        self.stop_btn = ttk.Button(btn_frame, text="Stop", command=self.stop, width=10, state="disabled")
        self.stop_btn.grid(row=0, column=1, padx=8)

        reset_btn = ttk.Button(btn_frame, text="Reset Count", command=self.reset_count, width=12)
        reset_btn.grid(row=0, column=2, padx=8)

        # ── Start thread only once ──
        self.clicker_thread = threading.Thread(target=self.clicker_loop, daemon=True)
        self.clicker_thread.start()

    def show_error(self, msg):
        self.status_label.config(text=msg, foreground="red")

    def update_status(self, text, color="black"):
        self.status_label.config(text=text, foreground=color)

    def start(self):
        if not self.running:
            self.running = True
            self.start_btn.config(state="disabled")
            self.stop_btn.config(state="normal")
            self.update_status("Running... (scroll/use mouse normally)", "green")

    def stop(self):
        self.running = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.update_status("Stopped", "orange")

    def reset_count(self):
        self.click_count = 0
        self.count_label.config(text="Clicks: 0")

    def clicker_loop(self):
        while True:  # thread lives forever (daemon)
            if not self.running:
                time.sleep(0.3)
                continue

            now = time.time()

            with self.lock:
                if now - self.last_click_time < MIN_COOLDOWN:
                    time.sleep(0.15)
                    continue

            try:
                screen_pil = pyautogui.screenshot()
                screen = cv2.cvtColor(np.array(screen_pil), cv2.COLOR_RGB2BGR)

                res = cv2.matchTemplate(screen, self.template, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, max_loc = cv2.minMaxLoc(res)

                if max_val >= CONFIDENCE:
                    cx = max_loc[0] + self.w // 2
                    cy = max_loc[1] + self.h // 2
                    pos = (cx, cy)

                    do_click = True

                    with self.lock:
                        if self.last_clicked_pos:
                            dx = abs(cx - self.last_clicked_pos[0])
                            dy = abs(cy - self.last_clicked_pos[1])
                            if dx < POSITION_TOLERANCE[0] and dy < POSITION_TOLERANCE[1]:
                                if now - self.last_click_time < SAME_BUTTON_IGNORE_TIME:
                                    print(f"Ignored duplicate near {pos}  conf:{max_val:.3f}")
                                    do_click = False

                    if do_click:
                        print(f"CLICK → {pos}  conf:{max_val:.3f}")
                        pyautogui.moveTo(cx, cy, duration=HUMAN_MOVE_DURATION)
                        pyautogui.click()

                        with self.lock:
                            self.last_click_time = time.time()
                            self.last_clicked_pos = pos
                            self.click_count += 1

                        # Update GUI from main thread
                        self.root.after(0, lambda: self.count_label.config(text=f"Clicks: {self.click_count}"))
                        self.root.after(0, lambda: self.update_status(f"Clicked @ ({cx},{cy})", "blue"))

                        time.sleep(POST_CLICK_EXTRA)

            except Exception as e:
                print(f"Loop error: {e}")
                time.sleep(0.3)

            time.sleep(SCAN_INTERVAL)


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoFriendClicker(root)
    root.mainloop()