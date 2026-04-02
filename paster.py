import time
import subprocess
import pyperclip
import keyboard

def paste_text(text):
    if not text or not text.strip():
        return

    # Method 1: pyperclip + Ctrl+V with longer focus delay
    try:
        old = pyperclip.paste()
        pyperclip.copy(text)
        time.sleep(0.4)          # longer delay = window regains focus reliably
        keyboard.send('ctrl+v')
        time.sleep(0.15)
        pyperclip.copy(old)
        return
    except Exception:
        pass

    # Method 2: fallback — PowerShell clipboard (bypasses pyperclip bugs)
    try:
        safe = text.replace("'", "''")
        subprocess.run(
            ['powershell', '-command', f"Set-Clipboard -Value '{safe}'"],
            capture_output=True
        )
        time.sleep(0.4)
        keyboard.send('ctrl+v')
    except Exception as e:
        print(f"Paste failed: {e}")