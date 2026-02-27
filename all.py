import cv2
import numpy as np
import pyautogui
import time
import threading
import tkinter as tk
from tkinter import ttk
import sys
import random
import pyotp
import pyperclip
import re
import datetime


# ───────────────────────────────────────
#  SETTINGS – tune these
# ───────────────────────────────────────
TEMPLATE_PATH     = 'add_friend.png'
CONFIDENCE        = 0.60
SCAN_INTERVAL     = 0.3     # smaller = faster detection, but more CPU

# min seconds between clicks 
MIN_COOLDOWN = random.uniform(0.2, 0.3)
SAME_BUTTON_IGNORE_TIME = 2
POSITION_TOLERANCE = (60, 35)  # how close positions must be to be "same button"

HUMAN_MOVE_DURATION = 0.12
POST_CLICK_EXTRA    = 0.2

AUTO_COPY_DELAY = 1  # seconds to wait before auto-copying TOTP


# ───────────────────────────────────────
#  Bangladeshi Name Generator
# ───────────────────────────────────────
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


# ───────────────────────────────────────
#  Password Generator
# ───────────────────────────────────────
class PasswordGenerator:
    """Handles password generation in format like KJFearelL0227"""

    def generate(self):
        # Format: 2 uppercase + 5 lowercase + 1 uppercase + MM + DD (month and date)
        # Example: KJFearelL0227 (where 02 is month, 27 is date)
        upper1 = ''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ', k=2))
        lower = ''.join(random.choices('abcdefghijklmnopqrstuvwxyz', k=5))
        upper2 = random.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
        now = datetime.datetime.now()
        month_day = now.strftime("%m%d")  # 4 digits: MM + DD
        return f"{upper1}{lower}{upper2}{month_day}"




# ───────────────────────────────────────
#  Combined Auto App
# ───────────────────────────────────────
class CombinedAutoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Friend Clicker + 2FA TOTP")
        self.root.geometry("720x520")
        self.root.resizable(True, True)
        self.root.configure(bg="#f5f5f5")
        self.root.minsize(600, 400)

        # ── Auto Clicker State ──
        self.running = False
        self.click_count = 0
        self.last_click_time = 0.0
        self.last_clicked_pos = None
        self.scrolling = False
        self.scroll_enabled = True  # Toggle for auto-scroll
        self.lock = threading.Lock()


        # ── TOTP State ──
        self.secret = ""
        self.last_clipboard = ""
        self.first_copy_done = False
        self.name_gen = BangladeshiNameGenerator()
        self.used_names = set()
        self.password_gen = PasswordGenerator()
        self.current_name = ""
        self.current_password = ""
        self.copy_history = []


        # ── Load template ──
        self.template = cv2.imread(TEMPLATE_PATH, cv2.IMREAD_COLOR)
        if self.template is None:
            print(f"ERROR: Cannot load template: {TEMPLATE_PATH}")
            self.template = None
            self.h, self.w = 0, 0
        else:
            self.h, self.w = self.template.shape[:2]

        # ── Setup UI ──
        self._setup_ui()

        # ── Start threads ──
        self.clicker_thread = threading.Thread(target=self.clicker_loop, daemon=True)
        self.clicker_thread.start()
        
        self.scroll_thread = threading.Thread(target=self.scroll_loop, daemon=True)
        self.scroll_thread.start()

        # ── Start TOTP loop ──
        self._start_totp_loop()

    def _setup_ui(self):
        style = ttk.Style()
        style.configure("TLabel", background="#f5f5f5")
        style.configure("Header.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("Code.TLabel", font=("Consolas", 28, "bold"))
        style.configure("Timer.TLabel", font=("Segoe UI", 10))
        style.configure("Clicker.TLabel", font=("Helvetica", 14, "bold"))

        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill="both", expand=True)

        # ═══════════════════════════════════════
        # LEFT PANEL - Auto Clicker
        # ═══════════════════════════════════════
        left_frame = ttk.LabelFrame(main_frame, text=" Auto Friend Clicker ", padding=10)
        left_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))

        ttk.Label(left_frame, text="Add Friend Auto-Clicker", style="Header.TLabel").pack(pady=(0, 10))

        self.count_label = ttk.Label(left_frame, text="Clicks: 0", font=("Helvetica", 16))
        self.count_label.pack(pady=6)

        self.clicker_status_label = ttk.Label(left_frame, text="Ready – press Start", font=("Consolas", 10), foreground="gray")
        self.clicker_status_label.pack(pady=8)

        # Clicker Buttons
        btn_frame = ttk.Frame(left_frame)
        btn_frame.pack(pady=10)

        self.start_btn = ttk.Button(btn_frame, text="Start", command=self.start_clicker, width=10)
        self.start_btn.grid(row=0, column=0, padx=5)

        self.stop_btn = ttk.Button(btn_frame, text="Stop", command=self.stop_clicker, width=10, state="disabled")
        self.stop_btn.grid(row=0, column=1, padx=5)

        reset_btn = ttk.Button(btn_frame, text="Reset", command=self.reset_count, width=10)
        reset_btn.grid(row=0, column=2, padx=5)

        # Auto-scroll toggle
        self.scroll_toggle_var = tk.BooleanVar(value=True)
        self.scroll_toggle = ttk.Checkbutton(
            left_frame, 
            text="Auto-scroll ON", 
            variable=self.scroll_toggle_var,
            command=self.toggle_scroll,
            onvalue=True, 
            offvalue=False
        )
        self.scroll_toggle.pack(pady=5)

        # Template status

        if self.template is None:
            ttk.Label(left_frame, text="⚠ Template not found!", foreground="red", font=("Segoe UI", 9)).pack(pady=5)
        else:
            ttk.Label(left_frame, text=f"✓ Template loaded ({self.w}x{self.h})", foreground="green", font=("Segoe UI", 9)).pack(pady=5)

        # ═══════════════════════════════════════
        # RIGHT PANEL - TOTP & Names
        # ═══════════════════════════════════════
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))

        # ── TOTP Section ──
        totp_frame = ttk.LabelFrame(right_frame, text=" 2FA TOTP ", padding=10)
        totp_frame.pack(fill="x", pady=(0, 10))

        ttk.Label(totp_frame, text="Secret:", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.secret_label = ttk.Label(totp_frame, text="None", foreground="gray", wraplength=250, font=("Consolas", 9))
        self.secret_label.pack(anchor="w", pady=(2, 5))

        self.code_label = ttk.Label(totp_frame, text="------", style="Code.TLabel", foreground="#1e40af")
        self.code_label.pack(pady=5)

        self.timer_label = ttk.Label(totp_frame, text="", style="Timer.TLabel")
        self.timer_label.pack()

        # TOTP Buttons
        totp_btn_frame = ttk.Frame(totp_frame)
        totp_btn_frame.pack(pady=8)

        ttk.Button(totp_btn_frame, text="📋 Copy OTP", command=self.manual_copy, width=12).pack(side="left", padx=3)
        ttk.Button(totp_btn_frame, text="🗑 Clear", command=self.clear_secret, width=10).pack(side="left", padx=3)

        ttk.Label(totp_frame, text=f"Auto-copy in {AUTO_COPY_DELAY:.1f}s", font=("Segoe UI", 8), foreground="gray").pack()

        # ── Names Section ──
        names_frame = ttk.LabelFrame(right_frame, text=" Random BD Name (click to copy) ", padding=8)
        names_frame.pack(fill="x", pady=(0, 5))

        self.name_label = ttk.Label(
            names_frame,
            text="",
            foreground="#2563eb",
            cursor="hand2",
            font=("Segoe UI", 12),
            padding=(5, 3)
        )
        self.name_label.pack(pady=5)
        self.name_label.bind("<Button-1>", lambda e: self._copy_name(self.current_name))

        ttk.Button(names_frame, text="🔄 Refresh Name", command=self._refresh_names, width=15).pack(pady=(5, 0))

        # ── Passwords Section ──
        passwords_frame = ttk.LabelFrame(right_frame, text=" Random Password (click to copy) ", padding=8)
        passwords_frame.pack(fill="x", pady=(0, 5))

        self.password_label = ttk.Label(
            passwords_frame,
            text="",
            foreground="#dc2626",
            cursor="hand2",
            font=("Consolas", 12),
            padding=(5, 3)
        )
        self.password_label.pack(pady=5)
        self.password_label.bind("<Button-1>", lambda e: self._copy_password(self.current_password))

        ttk.Button(passwords_frame, text="🔄 Refresh Password", command=self._refresh_passwords, width=18).pack(pady=(5, 0))

        # ── Copy History Section ──
        history_frame = ttk.LabelFrame(right_frame, text=" Copy History ", padding=8)
        history_frame.pack(fill="both", expand=True)

        self.history_text = tk.Text(history_frame, height=6, wrap="word", font=("Segoe UI", 9))
        self.history_text.pack(fill="both", expand=True)
        self.history_text.config(state="disabled")

        # Status label at bottom
        self.status_label = ttk.Label(right_frame, text="", font=("Segoe UI", 9))
        self.status_label.pack(pady=(8, 0))

        # Initial loads
        self._refresh_names()
        self._refresh_passwords()


    # ═══════════════════════════════════════
    # Auto Clicker Methods
    # ═══════════════════════════════════════
    def start_clicker(self):
        if not self.running and self.template is not None:
            self.running = True
            self.start_btn.config(state="disabled")
            self.stop_btn.config(state="normal")
            self.update_clicker_status("Running... (scroll/use mouse normally)", "green")

    def stop_clicker(self):
        self.running = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.update_clicker_status("Stopped", "orange")

    def toggle_scroll(self):
        self.scroll_enabled = self.scroll_toggle_var.get()
        status = "enabled" if self.scroll_enabled else "disabled"
        print(f"Auto-scroll {status}")


    def reset_count(self):
        self.click_count = 0
        self.count_label.config(text="Clicks: 0")

    def update_clicker_status(self, text, color="black"):
        self.clicker_status_label.config(text=text, foreground=color)

    def clicker_loop(self):
        while True:
            if not self.running or self.template is None:
                time.sleep(0.3)
                continue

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

                        self.root.after(0, lambda: self.count_label.config(text=f"Clicks: {self.click_count}"))
                        self.root.after(0, lambda: self.update_clicker_status(f"Clicked @ ({cx},{cy})", "blue"))

                        time.sleep(POST_CLICK_EXTRA)

            except Exception as e:
                print(f"Loop error: {e}")
                time.sleep(0.3)

            time.sleep(SCAN_INTERVAL)

    def scroll_loop(self):
        """Scroll down every 6 seconds while running (if enabled)"""
        while True:
            if not self.running or not self.scroll_enabled:
                time.sleep(0.5)
                continue
            
            try:
                self.scrolling = True
                screen_w, screen_h = pyautogui.size()
                
                for _ in range(10):
                    pyautogui.scroll(-50, screen_w // 2, screen_h // 2)
                
                self.scrolling = False
                time.sleep(6)
            except Exception:
                self.scrolling = False
                time.sleep(1.0)


    # ═══════════════════════════════════════
    # TOTP Methods
    # ═══════════════════════════════════════
    def _start_totp_loop(self):
        self._totp_loop()
        self.root.after(900, self._start_totp_loop)

    def _totp_loop(self):
        clipboard = pyperclip.paste()
        if clipboard != self.last_clipboard:
            if self.is_2fa_key(clipboard):
                self.secret = clipboard.replace(" ", "").upper()
                self.secret_label.config(text=self.secret[:20] + "..." if len(self.secret) > 20 else self.secret, foreground="#111827")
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
                        int(AUTO_COPY_DELAY * 1000),
                        lambda c=code: self._delayed_copy(c)
                    )
                    self.first_copy_done = True

            except Exception:
                self.code_label.config(text="Invalid")
                self.timer_label.config(text="")
                self.show_status("❌ Invalid secret", "red")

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

    def _delayed_copy(self, code):
        if self.secret:
            pyperclip.copy(code)
            self.show_status(f"Auto-copied: {code}", "green")

    # ═══════════════════════════════════════
    # Name Generator Methods
    # ═══════════════════════════════════════
    def _refresh_names(self):
        attempts = 0
        name = self.name_gen.generate()
        while name in self.used_names and attempts < 30:
            name = self.name_gen.generate()
            attempts += 1
        
        self.current_name = name
        display_text = name.replace(" ", "  ")
        self.name_label.config(text=display_text)

    def _copy_name(self, name):
        copy_text = name.replace(" ", "\t\t")
        pyperclip.copy(copy_text)
        self.used_names.add(name)
        self.show_status(f"✓ Copied: {name}", "green")
        self._add_to_history(f"Name: {name}")
        self.root.after(800, self._refresh_names)


    # ═══════════════════════════════════════
    # Password Generator Methods
    # ═══════════════════════════════════════
    def _refresh_passwords(self):
        self.current_password = self.password_gen.generate()
        self.password_label.config(text=self.current_password)

    def _copy_password(self, password):
        pyperclip.copy(password)
        self.show_status(f"✓ Copied password: {password}", "green")
        self._add_to_history(f"Password: {password}")

    def _add_to_history(self, item):
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.copy_history.insert(0, f"[{timestamp}] {item}")
        # Keep only last 10 items
        self.copy_history = self.copy_history[:10]
        self._update_history_display()

    def _update_history_display(self):
        self.history_text.config(state="normal")
        self.history_text.delete(1.0, "end")
        for item in self.copy_history:
            self.history_text.insert("end", item + "\n")
        self.history_text.config(state="disabled")


    def show_status(self, text, color="green"):

        self.status_label.config(text=text, foreground=color)
        self.root.after(3600, lambda: self.status_label.config(text=""))


# ═══════════════════════════════════════
# Main Entry Point
# ═══════════════════════════════════════
if __name__ == "__main__":
    root = tk.Tk()
    app = CombinedAutoApp(root)
    root.mainloop()
