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
CONFIDENCE        = 0.70
SCAN_INTERVAL     = 0.1      # smaller = faster detection, but more CPU


# min seconds between clicks 
MIN_COOLDOWN = random.uniform(0.1, 0.3)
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
        self.scrolling = False  # Flag to pause clicking during scroll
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

        # ── Start threads only once ──
        self.clicker_thread = threading.Thread(target=self.clicker_loop, daemon=True)
        self.clicker_thread.start()
        
        self.scroll_thread = threading.Thread(target=self.scroll_loop, daemon=True)
        self.scroll_thread.start()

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

            # Skip clicking if currently scrolling
            if self.scrolling:
                time.sleep(0.1)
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

    def scroll_loop(self):
        """Scroll down every 3 seconds while running"""
        while True:
            if not self.running:
                time.sleep(0.5)
                continue
            
            try:
                # Set scrolling flag to pause clicking
                self.scrolling = True
                
                # Scroll down more at center of screen
                screen_w, screen_h = pyautogui.size()
                # Maximum scrolling power - extreme scroll
                for _ in range(10):
                    pyautogui.scroll(-50, screen_w // 2, screen_h // 2)
                
                # Clear scrolling flag to resume clicking
                self.scrolling = False
                time.sleep(6)  # Wait 5 seconds between scrolls
            except Exception:
                self.scrolling = False
                time.sleep(1.0)


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoFriendClicker(root)
    root.mainloop()

    import pyotp
import pyperclip
import time
import re
import tkinter as tk
from tkinter import ttk
import random


class BangladeshiNameGenerator:
    """Handles realistic Bangladeshi name generation"""
    
    def __init__(self):
        self.male_first = [
            "Ayan", "Raiyan", "Fahim", "Zayan", "Arham", "Ayaan", "Rayyan", "Ibrahim", "Abdullah",
            "Rafid", "Shayan", "Hamza", "Nayem", "Tahmid", "Sakib", "Mahir", "Ridwan", "Tanzim",
            "Sami", "Hasib", "Nabil", "Shafin", "Zaid", "Rehan", "Adib", "Yusuf", "Ayman", "Ruhan",
            "Mehedi", "Shakil", "Asif", "Imran", "Rakib", "Sabbir", "Jahid", "Fuad", "Tanvir"
        ]
        
        self.female_first = [
            "Adiba", "Muntaha", "Zarin", "Faria", "Jannatul", "Sumaiya", "Afia", "Nusrat",
            "Mahira", "Sabrina", "Ayesha", "Fatima", "Zara", "Raisa", "Lamiya", "Tanzila",
            "Sadia", "Nafisa", "Humaira", "Samia", "Rifah", "Anisa", "Lamia", "Fabia", "Maysha",
            "Nabila", "Tasnim", "Shaila", "Rifat", "Bushra", "Farzana", "Lubaba"
        ]
        
        self.last_names = [
            "Rahman", "Ahmed", "Hossain", "Islam", "Khan", "Mia", "Ali", "Sarker", "Chowdhury",
            "Uddin", "Akter", "Begum", "Das", "Roy", "Paul", "Saha", "Biswas", "Malik", "Molla",
            "Sheikh", "Patwary", "Talukder", "Howlader", "Gazi", "Mondol", "Bepari", "Bhuiyan",
            "Dewan", "Siddique", "Munshi"
        ]
    
    def generate(self):
        if random.random() < 0.52:
            first = random.choice(self.male_first)
        else:
            first = random.choice(self.female_first)
        
        last = random.choice(self.last_names)
        return f"{first} {last}"


class AutoTOTPApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto 2FA TOTP - Bangladesh")
        self.root.geometry("200x440")
        self.root.resizable(False, False)
        self.root.configure(bg="#f8f9fa")

        self.secret = ""
        self.last_clipboard = ""
        self.first_copy_done = False
        self.auto_copy_delay = 1.5
        
        self.name_gen = BangladeshiNameGenerator()
        self.used_names = set()           # temporary avoidance of immediate repeats
        
        self._setup_ui()
        self._refresh_names()
        self._start_loop()

    def _setup_ui(self):
        style = ttk.Style()
        style.configure("TLabel", background="#f8f9fa")
        style.configure("Header.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Code.TLabel", font=("Consolas", 32, "bold"))
        style.configure("Timer.TLabel", font=("Segoe UI", 10))

        main_frame = ttk.Frame(self.root, padding=16)
        main_frame.pack(fill="both", expand=True)

        # ── Secret & OTP Section ────────────────────────────────
        secret_frame = ttk.LabelFrame(main_frame, text=" Detected 2FA Secret ", padding=10)
        secret_frame.pack(fill="x", pady=(0, 12))

        ttk.Label(secret_frame, text="Secret key:", style="Header.TLabel").pack(anchor="w")
        self.secret_label = ttk.Label(secret_frame, text="None", foreground="gray", wraplength=280)
        self.secret_label.pack(anchor="w", pady=(4, 0))

        self.code_label = ttk.Label(main_frame, text="------", style="Code.TLabel", foreground="#1e40af")
        self.code_label.pack(pady=10)

        self.timer_label = ttk.Label(main_frame, text="", style="Timer.TLabel")
        self.timer_label.pack()

        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=12)
        ttk.Button(btn_frame, text="📋 Copy OTP Now", command=self.manual_copy).pack(side="left", padx=6)
        ttk.Button(btn_frame, text="🗑 Clear Secret", command=self.clear_secret).pack(side="left", padx=6)

        ttk.Label(main_frame, text=f"Auto-copy in {self.auto_copy_delay:.1f}s after new code",
                  font=("Segoe UI", 9), foreground="gray").pack(pady=(4, 12))

        # ── Random Names Section ────────────────────────────────
        names_container = ttk.LabelFrame(main_frame, text=" Random BD-style Names (click to copy) ", padding=10)
        names_container.pack(fill="both", expand=True)

        self.names_canvas = tk.Canvas(names_container, bg="#f8f9fa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(names_container, orient="vertical", command=self.names_canvas.yview)
        self.names_inner_frame = ttk.Frame(self.names_canvas)

        self.names_inner_frame.bind(
            "<Configure>",
            lambda e: self.names_canvas.configure(scrollregion=self.names_canvas.bbox("all"))
        )

        self.names_canvas.create_window((0, 0), window=self.names_inner_frame, anchor="nw")
        self.names_canvas.configure(yscrollcommand=scrollbar.set)

        self.names_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.status_label = ttk.Label(main_frame, text="", font=("Segoe UI", 10))
        self.status_label.pack(pady=(8, 0))

    def _refresh_names(self):
        # Clear old widgets
        for widget in self.names_inner_frame.winfo_children():
            widget.destroy()

        available = []
        attempts = 0
        while len(available) < 6 and attempts < 30:  # aim for ~6 names
            name = self.name_gen.generate()
            if name not in self.used_names and name not in available:
                available.append(name)
            attempts += 1

        # If too few → reset used and generate more
        if len(available) < 4:
            self.used_names.clear()
            while len(available) < 6:
                name = self.name_gen.generate()
                if name not in available:
                    available.append(name)

        # Create clickable labels
        for i, name in enumerate(available):
            display_text = name.replace(" ", "  ")  # visual hint
            lbl = ttk.Label(
                self.names_inner_frame,
                text=display_text,
                foreground="#2563eb",
                cursor="hand2",
                font=("Segoe UI", 10),
                padding=(8, 4)
            )
            lbl.grid(row=i, column=0, sticky="w", padx=8, pady=3)

            lbl.bind("<Button-1>", lambda e, n=name: self._copy_name(n))

    def _copy_name(self, name):
        copy_text = name.replace(" ", "\t\t")
        pyperclip.copy(copy_text)
        self.used_names.add(name)
        self.show_status(f"✓ Copied: {name}  (with double tab)", "green")
        self.root.after(800, self._refresh_names)  # slight delay for better UX

    def show_status(self, text, color="green"):
        self.status_label.config(text=text, foreground=color)
        self.root.after(3600, lambda: self.status_label.config(text=""))

    def is_2fa_key(self, text):
        cleaned = text.replace(" ", "").upper()
        return bool(re.match(r'^[A-Z2-7]+$', cleaned)) and len(cleaned) in (16, 20, 24, 28, 32)

    def manual_copy(self):
        if self.secret:
            code = pyotp.TOTP(self.secret).now()
            pyperclip.copy(code)
            self.show_status(f"✅ Copied: {code}", "green")

    def clear_secret(self):
        self.secret = ""
        self.secret_label.config(text="None", foreground="gray")
        self.code_label.config(text="------")
        self.timer_label.config(text="")
        self.first_copy_done = False
        self.show_status("Secret cleared", "gray")

    def _start_loop(self):
        self._loop()
        self.root.after(900, self._start_loop)  # ~every 0.9s

    def _loop(self):
        clipboard = pyperclip.paste()
        if clipboard != self.last_clipboard:
            if self.is_2fa_key(clipboard):
                self.secret = clipboard.replace(" ", "").upper()
                self.secret_label.config(text=self.secret, foreground="#111827")
                self.first_copy_done = False
                self.show_status("New secret detected ✓", "#2563eb")
            self.last_clipboard = clipboard

        if self.secret:
            try:
                totp = pyotp.TOTP(self.secret)
                code = totp.now()
                remaining = 30 - (int(time.time()) % 30)

                self.code_label.config(text=code)
                self.timer_label.config(text=f"next in {remaining}s")

                if not self.first_copy_done and 15 < remaining <= 28:
                    self.root.after(
                        int(self.auto_copy_delay * 1000),
                        lambda c=code: self._delayed_copy(c)
                    )
                    self.first_copy_done = True

            except Exception:
                self.code_label.config(text="Invalid Key")
                self.timer_label.config(text="")
                self.show_status("❌ Invalid secret format", "red")

    def _delayed_copy(self, code):
        if self.secret:
            pyperclip.copy(code)
            self.show_status(f"Auto-copied OTP: {code}", "green")


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoTOTPApp(root)
    root.mainloop() 