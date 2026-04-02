import tkinter as tk
import threading
import time
import subprocess
import os

# ── lazy imports (loaded after venv is active) ────────────────────────────────
from recorder    import AudioRecorder
from transcriber import Transcriber
from config      import HOTKEY, MODEL_SIZE, DEVICE, COMPUTE_TYPE, SAMPLE_RATE

# ── dimensions ────────────────────────────────────────────────────────────────
BAR_W    = 130
BAR_H_SM =  18      # idle: slim pill
BAR_H_LG =  42      # active: full pill with dots

# ── colours ───────────────────────────────────────────────────────────────────
BG         = '#111111'
DOT_ON     = '#ffffff'
DOT_OFF    = '#2a2a2a'
C_ORANGE   = '#ffa502'
C_GREEN    = '#2ed573'
C_RED      = '#ff4757'
TRANSPKEY  = '#010101'   # used as transparent colour on Windows


# ─────────────────────────────────────────────────────────────────────────────
class WhisperTypeApp:

    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)           # no title bar / borders
        self.root.wm_attributes('-topmost', True)  # always on top
        self.root.wm_attributes('-alpha', 0.55)    # faint at idle
        self.root.configure(bg=BG)

        # make window corners truly transparent (Windows only)
        self.root.wm_attributes('-transparentcolor', TRANSPKEY)

        self.is_recording = False
        self.model_ready  = False
        self._anim_job    = None
        self._frame       = 0
        self._menu_open   = False

        self.recorder    = AudioRecorder(sample_rate=SAMPLE_RATE)
        self.transcriber = None

        self._build_ui()
        self._bind_events()
        self._place(BAR_H_SM)

        # load model in background so UI appears instantly
        threading.Thread(target=self._load_model, daemon=True).start()

    # ══════════════════════════════════════════════════════════════════════════
    # GEOMETRY
    # ══════════════════════════════════════════════════════════════════════════

    def _place(self, h):
        """Centre bar horizontally, just above the taskbar."""
        sw      = self.root.winfo_screenwidth()
        sh      = self.root.winfo_screenheight()
        taskbar = 48          # Windows default taskbar height
        x       = (sw - BAR_W) // 2
        y       = sh - taskbar - h - 10
        self.root.geometry(f'{BAR_W}x{h}+{x}+{y}')

    # ══════════════════════════════════════════════════════════════════════════
    # UI BUILD
    # ══════════════════════════════════════════════════════════════════════════

    def _build_ui(self):
        self.cv = tk.Canvas(
            self.root,
            width=BAR_W, height=BAR_H_LG,
            bg=TRANSPKEY,
            highlightthickness=0
        )
        self.cv.pack()

        # ── pill background ──────────────────────────────────────────────────
        r = BAR_H_LG // 2
        self.pill = self._pill_rect(2, 1, BAR_W - 2, BAR_H_LG - 1, r,
                                    fill=BG, outline='#2a2a2a', width=1)

        # ── 3 dots centred ───────────────────────────────────────────────────
        cx, cy, dr = BAR_W // 2, BAR_H_LG // 2, 6
        offsets = [-22, 0, 22]
        self.dots = [
            self.cv.create_oval(
                cx + o - dr, cy - dr,
                cx + o + dr, cy + dr,
                fill=DOT_OFF, outline=''
            )
            for o in offsets
        ]
        self._show_dots(False)

        # ── idle dash hint (tiny centred line) ───────────────────────────────
        self.idle_line = self.cv.create_line(
            BAR_W // 2 - 18, BAR_H_SM // 2,
            BAR_W // 2 + 18, BAR_H_SM // 2,
            fill='#333333', width=2
        )

    def _pill_rect(self, x1, y1, x2, y2, r, **kw):
        """Smooth rounded rectangle (pill) drawn as a polygon."""
        pts = [
            x1+r, y1,  x2-r, y1,
            x2,   y1,  x2,   y1+r,
            x2,   y2-r,x2,   y2,
            x2-r, y2,  x1+r, y2,
            x1,   y2,  x1,   y2-r,
            x1,   y1+r,x1,   y1,
        ]
        return self.cv.create_polygon(pts, smooth=True, **kw)

    # ══════════════════════════════════════════════════════════════════════════
    # DOT HELPERS
    # ══════════════════════════════════════════════════════════════════════════

    def _show_dots(self, visible):
        state = 'normal' if visible else 'hidden'
        for d in self.dots:
            self.cv.itemconfig(d, state=state)

    def _reset_dots(self):
        for d in self.dots:
            self.cv.itemconfig(d, fill=DOT_OFF, state='hidden')

    def _dots_orange(self):
        """All 3 dots orange — processing state."""
        self._stop_anim()
        for d in self.dots:
            self.cv.itemconfig(d, fill=C_ORANGE, state='normal')

    # ══════════════════════════════════════════════════════════════════════════
    # DOT ANIMATION — one dot on at a time, cycling left → mid → right
    # ══════════════════════════════════════════════════════════════════════════

    def _animate(self):
        bright = self._frame % 3
        for i, d in enumerate(self.dots):
            self.cv.itemconfig(
                d,
                fill=DOT_ON if i == bright else DOT_OFF,
                state='normal'
            )
        self._frame   += 1
        self._anim_job = self.root.after(300, self._animate)

    def _stop_anim(self):
        if self._anim_job:
            self.root.after_cancel(self._anim_job)
            self._anim_job = None

    # ══════════════════════════════════════════════════════════════════════════
    # EXPAND / COLLAPSE
    # ══════════════════════════════════════════════════════════════════════════

    def _expand(self):
        self.cv.itemconfig(self.idle_line, state='hidden')
        self._place(BAR_H_LG)
        self.root.geometry(f'{BAR_W}x{BAR_H_LG}')
        self.root.wm_attributes('-alpha', 0.96)

    def _collapse(self):
        self._stop_anim()
        self._reset_dots()
        self.cv.itemconfig(self.idle_line, state='normal')
        self._place(BAR_H_SM)
        self.root.geometry(f'{BAR_W}x{BAR_H_SM}')
        self.root.wm_attributes('-alpha', 0.55)

    # ══════════════════════════════════════════════════════════════════════════
    # MODEL LOADING
    # ══════════════════════════════════════════════════════════════════════════

    def _load_model(self):
        self.transcriber = Transcriber(MODEL_SIZE, DEVICE, COMPUTE_TYPE)
        self.model_ready = True
        self.root.after(0, self._on_ready)

    def _on_ready(self):
        # flash green to tell user the app is ready
        self.cv.itemconfig(self.pill, fill='#1a3a1a')
        self.root.after(800, lambda: self.cv.itemconfig(self.pill, fill=BG))
        self._register_hotkeys()

    # ══════════════════════════════════════════════════════════════════════════
    # HOTKEYS
    # ══════════════════════════════════════════════════════════════════════════

    def _register_hotkeys(self):
        import keyboard
        keyboard.add_hotkey(HOTKEY,           lambda: self.root.after(0, self._toggle))
        keyboard.add_hotkey('ctrl+shift+q',   lambda: self.root.after(0, self._quit))

    # ══════════════════════════════════════════════════════════════════════════
    # CORE TOGGLE
    # ══════════════════════════════════════════════════════════════════════════

    def _toggle(self):
        if not self.model_ready:
            return
        if not self.is_recording:
            self._start()
        else:
            self._stop()

    def _start(self):
        self.is_recording = True
        self.recorder.start()
        self._expand()
        self._frame = 0
        self._animate()

    def _stop(self):
        self.is_recording = False
        audio = self.recorder.stop()
        self._dots_orange()
        threading.Thread(
            target=self._run_transcribe,
            args=(audio,),
            daemon=True
        ).start()

    def _run_transcribe(self, audio):
        if audio is not None and len(audio) > 1600:
            text = self.transcriber.transcribe(audio)
            if text:
                self._paste(text)
        self.root.after(0, self._collapse)

    # ══════════════════════════════════════════════════════════════════════════
    # PASTE  (robust two-method approach)
    # ══════════════════════════════════════════════════════════════════════════

    def _paste(self, text):
        import keyboard as kb
        import pyperclip

        # Method 1 — pyperclip + Ctrl+V
        try:
            old = pyperclip.paste()
            pyperclip.copy(text)
            time.sleep(0.4)       # wait for focus to return to target window
            kb.send('ctrl+v')
            time.sleep(0.15)
            pyperclip.copy(old)   # restore old clipboard content
            return
        except Exception:
            pass

        # Method 2 — PowerShell fallback (handles edge cases pyperclip misses)
        try:
            safe = text.replace("'", "''")
            subprocess.run(
                ['powershell', '-command', f"Set-Clipboard -Value '{safe}'"],
                capture_output=True
            )
            time.sleep(0.4)
            kb.send('ctrl+v')
        except Exception as e:
            print(f'[WhisperType] Paste error: {e}')

    # ══════════════════════════════════════════════════════════════════════════
    # RIGHT-CLICK MENU
    # ══════════════════════════════════════════════════════════════════════════

    def _show_menu(self, event):
        menu = tk.Menu(
            self.root, tearoff=0,
            bg='#1a1a1a', fg='#cccccc',
            activebackground='#ff4757',
            activeforeground='#ffffff',
            font=('Segoe UI', 9),
            bd=0, relief='flat'
        )
        status = 'Ready' if self.model_ready else 'Loading model...'
        menu.add_command(
            label=f'WhisperType  ·  {status}',
            state='disabled'
        )
        menu.add_separator()
        menu.add_command(
            label='⏹  Stop Recording' if self.is_recording else '⏺  Start Recording',
            command=self._toggle
        )
        menu.add_separator()
        menu.add_command(label='✕  Quit  (Ctrl+Shift+Q)', command=self._quit)

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    # ══════════════════════════════════════════════════════════════════════════
    # DRAG  (click + drag anywhere on bar to reposition)
    # ══════════════════════════════════════════════════════════════════════════

    def _bind_events(self):
        for w in (self.root, self.cv):
            w.bind('<Button-1>',   self._drag_start)
            w.bind('<B1-Motion>',  self._drag_move)
            w.bind('<Button-3>',   self._show_menu)   # right-click

    def _drag_start(self, e):
        self._dx, self._dy = e.x, e.y

    def _drag_move(self, e):
        x = self.root.winfo_x() + e.x - self._dx
        y = self.root.winfo_y() + e.y - self._dy
        self.root.geometry(f'+{x}+{y}')

    # ══════════════════════════════════════════════════════════════════════════
    # QUIT
    # ══════════════════════════════════════════════════════════════════════════

    def _quit(self):
        try:
            import keyboard
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        self.root.destroy()

    # ══════════════════════════════════════════════════════════════════════════
    # RUN
    # ══════════════════════════════════════════════════════════════════════════

    def run(self):
        self.root.mainloop()