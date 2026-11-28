"""Original synthesized impact/fanfare and nonblocking Tk celebration."""
from array import array
import math
from pathlib import Path
import random
import sys
import time
import tkinter as tk
import wave


def make_sound(path, grand=False):
    rate, length = 22050, 3.8 if grand else 2.6
    rng = random.Random(71)
    samples = array('h')
    for i in range(int(rate * length)):
        t = i / rate
        # Falling bass impact with a decaying noisy crash.
        signal = .55 * math.sin(2 * math.pi * (44*t + 70*(1-math.exp(-10*t))/10)) * math.exp(-2.5*t)
        signal += .22 * rng.uniform(-1, 1) * math.exp(-5*t)
        notes = (261.63, 329.63, 392, 523.25) if grand else (261.63, 392, 523.25)
        for n, frequency in enumerate(notes):
            age = t - .28 - n * .19
            if age > 0:
                envelope = min(1, age * 35) * math.exp(-age * 2.4)
                signal += .10 * envelope * (math.sin(2*math.pi*frequency*age) + .25*math.sin(4*math.pi*frequency*age))
        if grand and t > 1.2:
            age = t - 1.2
            signal += .2 * math.sin(2*math.pi*55*age) * math.exp(-3*age)
        fade = min(1, t * 120, max(0, (length - t) * 8))
        samples.append(int(max(-.85, min(.85, signal * fade)) * 32767))
    if sys.byteorder != 'little':
        samples.byteswap()
    with wave.open(str(path), 'wb') as out:
        out.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        out.writeframes(samples.tobytes())


class Celebration:
    def __init__(self, root, directory):
        self.root, self.window, self.job = root, None, None
        directory = Path(directory)
        directory.mkdir(exist_ok=True)
        self.paths = [directory / 'impact.wav', directory / 'grand-impact.wav']
        for grand, path in enumerate(self.paths):
            if not path.exists():
                make_sound(path, bool(grand))

    def stop_sound(self):
        if sys.platform == 'win32':
            import winsound
            winsound.PlaySound(None, 0)

    def close(self):
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None
        if self.window is not None:
            self.window.destroy()
            self.window = None
        self.stop_sound()

    def show(self, seconds, sound=True, preview=False):
        self.close()
        grand = seconds % 3600 == 0
        self.sound_error = None
        if sound and sys.platform == 'win32':
            import winsound
            try:
                winsound.PlaySound(str(self.paths[int(grand)]), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            except RuntimeError as exc:
                self.sound_error = str(exc)
        window = self.window = tk.Toplevel(self.root)
        window.title('努力大爆発！')
        window.overrideredirect(True)
        window.attributes('-topmost', True)
        w = min(960, window.winfo_screenwidth() - 60)
        h = min(560, window.winfo_screenheight() - 100)
        x = (window.winfo_screenwidth() - w) // 2
        y = (window.winfo_screenheight() - h) // 2
        window.geometry(f'{w}x{h}+{x}+{y}')
        canvas = tk.Canvas(window, bg='#160e22', highlightthickness=4, highlightbackground='#ffbd45')
        canvas.pack(fill='both', expand=True)
        window.bind('<Escape>', lambda _: self.close())
        window.bind('<Button-1>', lambda _: self.close())
        window.protocol('WM_DELETE_WINDOW', self.close)
        rng = random.Random()
        particles = [(rng.random()*w, -rng.random()*h, rng.uniform(-85,85), rng.uniform(80,220), rng.choice(['#ff7045','#ffd166','#fff2d5','#fa5f9b'])) for _ in range(120 if grand else 75)]
        started = time.monotonic()
        label = f'{seconds // 3600}時間' if grand else f'{seconds // 60}分'
        def frame():
            if self.window is None:
                return
            t = time.monotonic() - started
            if t >= 5.5:
                self.close()
                return
            canvas.delete('all')
            cx, cy = w/2, h*.43
            for n in range(24):
                angle = n * math.tau/24 + .035*t
                r = 150 + min(t, 1) * 50
                canvas.create_line(cx+math.cos(angle)*r, cy+math.sin(angle)*r, cx+math.cos(angle)*w, cy+math.sin(angle)*w, fill='#5b2940', width=9 if n%2 else 3)
            for px, py, vx, vy, color in particles:
                ax = (px + vx*t) % w
                ay = (py + vy*t + 18*t*t) % h
                canvas.create_rectangle(ax, ay, ax+7, ay+14, fill=color, outline='')
            scale = 1 + .22*math.exp(-4*t)*math.sin(t*22)
            size = int(min(68, w/13)*scale)
            canvas.create_text(cx, h*.17, text='限 界 突 破' if grand else '努 力 大 爆 発', fill='#ffd166', font=('Yu Gothic UI', 25, 'bold'))
            canvas.create_text(cx+4, cy+5, text='ドォーーーン！！', fill='#a52b32', font=('Yu Gothic UI', size, 'bold'))
            canvas.create_text(cx, cy, text='ドォーーーン！！', fill='#fff1c9', font=('Yu Gothic UI', size, 'bold'))
            canvas.create_text(cx, h*.64, text=f'今日の努力  {label} 突破！', fill='#ffb34d', font=('Yu Gothic UI', min(34, int(w/23)), 'bold'))
            canvas.create_text(cx, h*.78, text='積み上げた自分に、盛大な拍手！', fill='#ffffff', font=('Yu Gothic UI', 18, 'bold'))
            canvas.create_text(cx, h*.93, text=('お試し演出・記録は増えません' if preview else 'タイマーは加算を継続中')+'  /  クリックで閉じる', fill='#c4b4c9', font=('Yu Gothic UI', 11))
            self.job = self.root.after(33, frame)
        frame()
