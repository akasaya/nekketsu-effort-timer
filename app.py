import csv
import os
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from uuid import uuid4

from core import Store, Timer, duration
from effects import Celebration

# uv's version alias may prevent Tcl from resolving its library directory.
_tcl = Path(sys.base_prefix).resolve() / 'tcl'
if (_tcl / 'tcl8.6' / 'init.tcl').exists():
    os.environ['TCL_LIBRARY'] = str(_tcl / 'tcl8.6')
    os.environ['TK_LIBRARY'] = str(_tcl / 'tk8.6')

BG, PANEL, TEXT, MUTED, FIRE = '#15181f', '#212630', '#f5f3ef', '#a9b1bf', '#ff7045'


class App:
    def __init__(self, root, store, effects_dir=None):
        self.root, self.store = root, store
        self.timer = Timer(store)
        self.session = uuid4().hex
        self.effects = Celebration(root, effects_dir or Path(__file__).parent / 'data')
        self.sound = tk.BooleanVar(value=store.setting('sound', '1') == '1')
        self.animations = tk.BooleanVar(value=store.setting('animations', '1') == '1')
        root.title('熱血努力タイマー')
        root.geometry('600x760')
        root.minsize(540, 680)
        root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW', self.close)
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', font=('Yu Gothic UI', 11))
        style.configure('TCombobox', padding=7)
        style.configure('TNotebook', background=BG, borderwidth=0)
        style.configure('TNotebook.Tab', padding=(16, 9))
        style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=TEXT, rowheight=32, borderwidth=0)
        style.configure('Treeview.Heading', background=BG, foreground=TEXT, padding=7)
        style.map('Treeview', background=[('selected', '#904326')])
        style.configure('Effort.Horizontal.TProgressbar', troughcolor=PANEL, background=FIRE, borderwidth=0)
        outer = tk.Frame(root, bg=BG)
        outer.pack(fill='both', expand=True, padx=24, pady=18)
        header = tk.Frame(outer, bg=BG)
        header.pack(fill='x')
        self.label(header, '熱血努力タイマー', 22, bold=True).pack(side='left')
        self.pinned = tk.BooleanVar()
        tk.Checkbutton(header, text='最前面', variable=self.pinned, command=lambda: root.attributes('-topmost', self.pinned.get()), bg=BG, fg=MUTED, selectcolor=PANEL, activebackground=BG, activeforeground=TEXT).pack(side='right')
        self.label(outer, '一秒ずつ、努力を積み上げよう。', 11, MUTED).pack(anchor='w', pady=(0, 16))
        card = tk.Frame(outer, bg=PANEL, padx=20, pady=18)
        card.pack(fill='x')
        self.day_label = self.label(card, '', 12, MUTED, bg=PANEL)
        self.day_label.pack()
        self.big = self.label(card, '00:00:00', 48, FIRE, True, PANEL)
        self.big.configure(font=('Consolas', 48, 'bold'))
        self.big.pack(pady=2)
        self.current = self.label(card, '', 12, bg=PANEL)
        self.current.pack()
        self.progress = ttk.Progressbar(card, style='Effort.Horizontal.TProgressbar', maximum=100)
        self.progress.pack(fill='x', pady=(16, 8))
        goalrow = tk.Frame(card, bg=PANEL)
        goalrow.pack(fill='x')
        self.goal_label = self.label(goalrow, '', 11, MUTED, bg=PANEL)
        self.goal_label.pack(side='left')
        self.button(goalrow, '目標設定', self.goal_dialog, small=True).pack(side='right')
        self.task = tk.StringVar(value=store.setting('task', '勉強'))
        self.task_box = ttk.Combobox(outer, textvariable=self.task, values=['勉強', '筆記', '読書', '論文作業', 'ブログ', 'その他'])
        self.task_box.pack(fill='x', pady=(16, 8))
        self.action = self.button(outer, '努力を開始', self.toggle, accent=True)
        self.action.pack(fill='x', ipady=8)
        self.status = self.label(outer, '準備できたら開始。時間の上限はありません。', 11, MUTED)
        self.status.pack(pady=9)
        self.alltime = self.label(outer, '', 12, bold=True)
        self.alltime.pack(anchor='w', pady=(0, 10))
        effectrow = tk.Frame(outer, bg=BG)
        effectrow.pack(fill='x', pady=(0, 8))
        for text, variable, key in [('派手な演出', self.animations, 'animations'), ('効果音', self.sound, 'sound')]:
            tk.Checkbutton(effectrow, text=text, variable=variable, command=lambda k=key, v=variable: self.save_effect_setting(k, v.get()), bg=BG, fg=TEXT, selectcolor=PANEL, activebackground=BG, activeforeground=TEXT).pack(side='left')
        self.button(effectrow, 'ドーン！お試し', lambda: self.celebrate(3600, preview=True), small=True).pack(side='right')
        notebook = ttk.Notebook(outer)
        notebook.pack(fill='both', expand=True)
        self.today_tree = self.tree(notebook, '今日の内訳', ('作業', '時間'))
        self.days_tree = self.tree(notebook, '日別', ('日付', '時間'))
        self.records_tree = self.tree(notebook, '記録', ('日付', '作業', '時間'))
        footer = tk.Frame(outer, bg=BG)
        footer.pack(fill='x', side='bottom', before=notebook, pady=(12, 0))
        self.button(footer, '記録を追加', self.add_dialog, small=True).pack(side='left')
        self.button(footer, '選択記録を削除', self.delete_record, small=True).pack(side='left', padx=8)
        self.button(footer, 'CSV保存', self.export, small=True).pack(side='right')
        self.refresh()
        self.job = root.after(1000, self.heartbeat)

    def label(self, parent, text, size=11, color=TEXT, bold=False, bg=BG):
        return tk.Label(parent, text=text, bg=bg, fg=color, font=('Yu Gothic UI', size, 'bold' if bold else 'normal'))

    def button(self, parent, text, command, accent=False, small=False):
        return tk.Button(parent, text=text, command=command, bg=FIRE if accent else PANEL, fg='#15181f' if accent else TEXT, activebackground='#ff916d', activeforeground='#15181f', relief='flat', borderwidth=0, cursor='hand2', padx=12, pady=6, font=('Yu Gothic UI', 10 if small else 15, 'bold'))

    def tree(self, notebook, title, columns):
        frame = tk.Frame(notebook, bg=PANEL)
        notebook.add(frame, text=title)
        tree = ttk.Treeview(frame, columns=columns, show='headings', height=5)
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=145, minwidth=75, anchor='w')
        scroll = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        tree.pack(fill='both', expand=True)
        return tree

    def checkpoint(self):
        now = datetime.now()
        days = {now.date().isoformat()}
        if self.timer.running:
            days.add(self.timer.wall.date().isoformat())
        before = {day: self.store.total(day) for day in days}
        suspended = self.timer.tick(now, time.monotonic())
        for day in sorted(days):
            milestone = self.store.claim_milestone(day, before[day], self.store.total(day))
            if milestone:
                self.celebrate(milestone)
        if suspended:
            self.status.configure(text='スリープ等の空白を除外し、一時停止しました。')
            self.sync_controls()

    def save_effect_setting(self, key, value):
        self.store.set_setting(key, '1' if value else '0')
        if not value:
            if key == 'sound':
                self.effects.stop_sound()
            else:
                self.effects.close()

    def celebrate(self, seconds, preview=False):
        if self.animations.get() or preview:
            self.effects.show(seconds, sound=self.sound.get(), preview=preview)
            if self.effects.sound_error:
                self.status.configure(text='演出中（効果音を再生できませんでした）')

    def heartbeat(self):
        try:
            self.checkpoint()
            self.refresh()
        except Exception as exc:
            self.timer.running = False
            self.sync_controls()
            self.status.configure(text='保存エラーのため停止しました。')
            messagebox.showerror('記録の保存エラー', str(exc), parent=self.root)
        self.job = self.root.after(1000, self.heartbeat)

    def sync_controls(self):
        self.action.configure(text='休憩する' if self.timer.running else '努力を再開' if self.timer.elapsed else '努力を開始')
        self.task_box.configure(state='disabled' if self.timer.running else 'normal')

    def toggle(self):
        if self.timer.running:
            self.checkpoint()
            self.timer.running = False
            self.status.configure(text='休憩中。ここまでの努力は保存済み。')
        else:
            task = self.task.get().strip()[:100] or '勉強'
            self.task.set(task)
            self.store.set_setting('task', task)
            self.timer.start(datetime.now(), time.monotonic(), task, self.session)
            self.status.configure(text='積み上げ中！ 目標を超えても、そのまま続行。')
        self.sync_controls()
        self.refresh()

    def fill(self, tree, rows):
        selected = tree.selection()
        position = tree.yview()[0]
        tree.delete(*tree.get_children())
        for key, values in rows:
            tree.insert('', 'end', iid=str(key), values=values)
        for key in selected:
            if tree.exists(key):
                tree.selection_add(key)
        tree.yview_moveto(position)

    def refresh(self):
        today = datetime.now().date().isoformat()
        total = self.store.total(today)
        goal = float(self.store.setting('goal_minutes', '120')) * 60
        self.day_label.configure(text=f'{today}  /  今日の努力')
        self.big.configure(text=duration(total))
        self.current.configure(text=f'今回の積み上げ  {duration(self.timer.elapsed)}')
        self.progress['value'] = min(100, total / goal * 100)
        self.goal_label.configure(text=f'目標 {goal / 3600:g}時間  ·  {total / goal * 100:.0f}%'+ ('  達成！' if total >= goal else ''))
        self.alltime.configure(text=f'累計の努力  {duration(self.store.total())}')
        self.fill(self.today_tree, [(task, (task, duration(seconds))) for task, seconds in self.store.tasks(today)])
        self.fill(self.days_tree, [(day, (day, duration(seconds))) for day, seconds in self.store.days()])
        self.fill(self.records_tree, [(key, (day, task, duration(seconds))) for key, day, task, seconds in self.store.records()])

    def dialog(self, title, fields, save):
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.configure(bg=BG)
        dialog.transient(self.root)
        dialog.resizable(False, False)
        entries = []
        for label, value in fields:
            self.label(dialog, label).pack(anchor='w', padx=20, pady=(12, 2))
            entry = ttk.Entry(dialog, width=34)
            entry.insert(0, value)
            entry.pack(padx=20)
            entries.append(entry)
        def submit():
            try:
                save([entry.get().strip() for entry in entries])
            except (ValueError, OverflowError) as exc:
                messagebox.showerror('入力を確認してください', str(exc), parent=dialog)
                return
            dialog.destroy()
            self.refresh()
        self.button(dialog, '保存', submit, accent=True).pack(fill='x', padx=20, pady=18)
        dialog.grab_set()
        entries[0].focus_set()

    def goal_dialog(self):
        def save(values):
            minutes = int(values[0])
            if not 1 <= minutes <= 1440:
                raise ValueError('目標は1〜1440分で入力してください。')
            self.store.set_setting('goal_minutes', minutes)
        self.dialog('一日の目標', [('目標（分）', self.store.setting('goal_minutes', '120'))], save)

    def add_dialog(self):
        def save(values):
            day = datetime.strptime(values[0], '%Y-%m-%d').date()
            minutes = int(values[2])
            if day > datetime.now().date() or not values[1] or not 1 <= minutes <= 1440:
                raise ValueError('今日以前の日付・作業名・1〜1440分を入力してください。')
            self.store.add(day.isoformat(), values[1][:100], minutes * 60, 'manual-' + uuid4().hex)
        self.dialog('計り忘れた努力を追加', [('日付（YYYY-MM-DD）', datetime.now().date().isoformat()), ('作業名', self.task.get()), ('作業時間（分）', '30')], save)

    def delete_record(self):
        selected = self.records_tree.selection()
        if not selected:
            messagebox.showinfo('記録を選択', '「記録」タブで削除する記録を選んでください。', parent=self.root)
            return
        if self.timer.running:
            messagebox.showinfo('先に休憩', '記録の削除は休憩中に行えます。', parent=self.root)
            return
        if messagebox.askyesno('記録の削除', '選択した記録を削除しますか？元に戻せません。', parent=self.root):
            for key in selected:
                self.store.delete(int(key))
            self.refresh()

    def export(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension='.csv', initialfile='effort-history.csv', filetypes=[('CSV', '*.csv')])
        if path:
            try:
                self.checkpoint()
                with open(path, 'w', encoding='utf-8-sig', newline='') as file:
                    writer = csv.writer(file)
                    writer.writerow(['日付', '作業', '秒', '時間'])
                    for _, day, task, seconds in self.store.records():
                        safe_task = "'" + task if task.startswith(('=', '+', '-', '@', '\t', '\r')) else task
                        writer.writerow([day, safe_task, round(seconds, 3), duration(seconds)])
                self.status.configure(text='CSVに保存しました。')
            except OSError as exc:
                messagebox.showerror('書き出しエラー', str(exc), parent=self.root)

    def close(self):
        try:
            self.checkpoint()
        except Exception as exc:
            messagebox.showerror('終了時の保存エラー', str(exc), parent=self.root)
            return
        self.root.after_cancel(self.job)
        self.effects.close()
        self.store.db.close()
        self.root.destroy()


def main():
    smoke = '--smoke-test' in sys.argv or '--effects-smoke-test' in sys.argv
    temporary = tempfile.TemporaryDirectory() if smoke else None
    data = Path(temporary.name) if temporary else Path(__file__).parent / 'data'
    data.mkdir(exist_ok=True)
    lock = open(data / 'instance.lock', 'a+b')
    lock.seek(0)
    if os.name == 'nt':
        import msvcrt
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            root = tk.Tk()
            root.withdraw()
            messagebox.showinfo('熱血努力タイマー', 'すでに起動しています。タスクバーを確認してください。')
            root.destroy()
            lock.close()
            return
    try:
        root = tk.Tk()
        app = App(root, Store(data / 'effort.sqlite3'), data)
        failures = []
        if smoke:
            def exercise():
                if '--effects-smoke-test' in sys.argv:
                    app.store.add(datetime.now().date().isoformat(), '演出テスト', 3599, 'test')
                app.toggle()
                root.after(1400, check_effect if '--effects-smoke-test' in sys.argv else finish)
            def check_effect():
                try:
                    app.checkpoint()
                    assert app.effects.window is not None
                    assert app.effects.sound_error is None
                    assert app.timer.running
                except Exception as exc:
                    failures.append(exc)
                root.after(6000, finish)
            def finish():
                try:
                    app.toggle()
                    assert app.store.total() >= 1
                    assert not app.timer.running
                    assert len(app.records_tree.get_children()) == (2 if '--effects-smoke-test' in sys.argv else 1)
                    if '--effects-smoke-test' in sys.argv:
                        assert app.effects.window is None
                        assert app.timer.elapsed >= 7
                except Exception as exc:
                    failures.append(exc)
                finally:
                    app.close()
            root.after(100, exercise)
        root.mainloop()
        if failures:
            raise failures[0]
    finally:
        lock.close()
        if temporary:
            temporary.cleanup()


if __name__ == '__main__':
    main()
