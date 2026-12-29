import json
import random
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
import time
import io

try:
    import pygame
except ImportError:
    pygame = None

try:
    from PIL import Image, ImageTk, ImageDraw
except ImportError:
    Image = ImageTk = ImageDraw = None

try:
    from mutagen import File as MutagenFile
except ImportError:
    MutagenFile = None

SUPPORTED = {".mp3", ".wav", ".ogg", ".flac"}
DATA_DIR = Path.home() / "AppData" / "Roaming" / "MelodyPlayer"
LIBRARY_FILE = DATA_DIR / "library.json"
BG = "#000000"
FG = "#f4f4f4"
MUTED = "#777777"


class MelodyPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("Melody")
        self.root.geometry("1080x720")
        self.root.minsize(820, 600)
        self.root.configure(bg=BG)

        self.tracks = []
        self.current_index = -1
        self.is_playing = False
        self.is_paused = False
        self.duration = 0
        self.started_at = 0
        self.paused_at = 0
        self.dragging_seek = False
        self.cover_photo = None
        self.cover_cache = {}
        self.library_visible = False
        self._load_library()

        if pygame:
            try:
                pygame.mixer.init()
                pygame.mixer.music.set_volume(0.75)
            except Exception as exc:
                messagebox.showerror("Аудиосистема", f"Не удалось запустить звук:\n{exc}")
        else:
            messagebox.showerror(
                "Не установлена библиотека pygame",
                "Установи зависимости командой:\npython -m pip install -r requirements.txt"
            )

        self._build_player()
        self._build_library()
        self._show_track()
        self._tick()
        self.root.protocol("WM_DELETE_WINDOW", self._close)
    def _volume_changed(self, value):
        volume = max(0.0, min(1.0, float(value) / 100))
        pygame.mixer.music.set_volume(volume)

        if volume == 0:
            self.volume_icon.config(text="🔇")
        else:
            self.volume_icon.config(text="🔊")
    def _load_library(self):
        try:
            if LIBRARY_FILE.exists():
                raw = json.loads(LIBRARY_FILE.read_text(encoding="utf-8"))
                self.tracks = [p for p in raw if Path(p).is_file()
                               and Path(p).suffix.lower() in SUPPORTED]
        except Exception:
            self.tracks = []

    def _save_library(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        LIBRARY_FILE.write_text(json.dumps(self.tracks, ensure_ascii=False, indent=2),
                                encoding="utf-8")

    def _build_player(self):
        # Main screen closely follows the supplied reference: cover, title,
        # large outlined play control, previous/next arrows and a long seek bar.
        self.main = tk.Frame(self.root, bg=BG)
        self.main.pack(fill="both", expand=True)

        self.library_button = tk.Button(
            self.main, text="☰  ВСЯ МУЗЫКА", command=self.toggle_library,
            bg=BG, fg="#cfcfcf", activebackground="#161616",
            activeforeground=FG, bd=0, relief="flat",
            font=("Segoe UI", 10, "bold"), cursor="hand2"
        )
        self.library_button.place(relx=0.045, rely=0.045, anchor="nw")

        self.stage = tk.Frame(self.main, bg=BG)
        self.stage.place(relx=0.5, rely=0.43, anchor="center", relwidth=0.78)

        self.cover_label = tk.Label(self.stage, bg="#101010", fg="#777777",
                                    text="♫", font=("Segoe UI", 60))
        self.cover_label.place(relx=0.0, rely=0.0, anchor="nw",
                               relwidth=0.43, relheight=0.68)

        self.right = tk.Frame(self.stage, bg=BG)
        self.right.place(relx=0.48, rely=0.0, relwidth=0.52, relheight=0.95)

        self.song_title = tk.Label(self.right, text="Добавь свою музыку",
                                   bg=BG, fg=FG, anchor="w",
                                   font=("Segoe UI", 17, "bold"))
        self.song_title.pack(fill="x", pady=(5, 28))

        self.artist_label = tk.Label(self.right, text="Твоя музыка — в одном месте",
                                     bg=BG, fg="#999999", anchor="w",
                                     font=("Segoe UI", 10))
        self.artist_label.pack(fill="x", pady=(0, 18))

        self.play_canvas = tk.Canvas(self.right, width=250, height=250,
                                     bg=BG, highlightthickness=0)
        self.play_canvas.pack(anchor="center", pady=(0, 0))
        self.play_canvas.bind("<Button-1>", lambda e: self.toggle_play())
        self.play_canvas.bind("<Enter>", lambda e: self.play_canvas.config(cursor="hand2"))
        self.play_canvas.bind("<Leave>", lambda e: self.play_canvas.config(cursor=""))
        self._draw_play_button()

        controls = tk.Frame(self.right, bg=BG)
        controls.pack(anchor="center", pady=(0, 0))
        self.prev_canvas = tk.Canvas(controls, width=66, height=64, bg=BG,
                                     highlightthickness=0, cursor="hand2")
        self.prev_canvas.pack(side="left", padx=12)
        self._draw_arrow(self.prev_canvas, "left")
        self.prev_canvas.bind("<Button-1>", lambda e: self.previous_track())

        self.next_canvas = tk.Canvas(controls, width=66, height=64, bg=BG,
                                     highlightthickness=0, cursor="hand2")
        self.next_canvas.pack(side="left", padx=12)
        self._draw_arrow(self.next_canvas, "right")
        self.next_canvas.bind("<Button-1>", lambda e: self.next_track())

        self.timeline = tk.Frame(self.main, bg=BG)
        self.timeline.place(relx=0.065, rely=0.79, relwidth=0.87, height=48)
        self.elapsed_label = tk.Label(self.timeline, text="0:00", bg=BG,
                                      fg="#8a8a8a", font=("Segoe UI", 9))
        self.elapsed_label.pack(side="left", padx=(0, 12))
        self.seek_var = tk.DoubleVar(value=0)
        self.seek = tk.Scale(self.timeline, from_=0, to=100, orient="horizontal",
                             variable=self.seek_var, showvalue=False,
                             bg=BG, fg=FG, troughcolor="#eeeeee",
                             activebackground="#ffffff", highlightthickness=0,
                             bd=0, sliderlength=22, width=4,
                             command=self._seek_changed)
        self.seek.pack(side="left", fill="x", expand=True)
        self.seek.bind("<ButtonPress-1>", self._seek_press)
        self.seek.bind("<ButtonRelease-1>", self._seek_release)
        self.total_label = tk.Label(self.timeline, text="0:00", bg=BG,
                                    fg="#8a8a8a", font=("Segoe UI", 9))
        self.total_label.pack(side="left", padx=(12, 0))
        self.volume_var = tk.DoubleVar(value=75)

        self.volume_icon = tk.Label(
            self.main, text="🔊", bg=BG, fg=FG,
            font=("Segoe UI", 13)
        )
        self.volume_icon.place(relx=0.79, rely=0.96, anchor="e")

        self.volume_scale = tk.Scale(
            self.main, from_=0, to=100,
            orient="horizontal",
            variable=self.volume_var,
            command=self._volume_changed,
            showvalue=False,
            bg=BG, fg=FG, troughcolor="#555555",
            activebackground="#ffffff",
            highlightthickness=0, bd=0,
            sliderlength=16, width=4, length=140
        )
        self.volume_scale.place(relx=0.97, rely=0.96, anchor="e")
        self.bottom = tk.Frame(self.main, bg=BG)
        self.bottom.place(relx=0.5, rely=0.96, anchor="s")
        tk.Button(self.bottom, text="＋  Добавить музыку", command=self.add_files,
                  bg=BG, fg="#777777", activebackground=BG,
                  activeforeground=FG, bd=0, font=("Segoe UI", 9),
                  cursor="hand2").pack()
        
    def _draw_play_button(self):
        c = self.play_canvas
        c.delete("all")
        c.create_oval(12, 12, 238, 238, outline=FG, width=4)
        if self.is_playing:
            c.create_rectangle(91, 77, 116, 173, outline=FG, width=5)
            c.create_rectangle(137, 77, 162, 173, outline=FG, width=5)
        else:
            c.create_polygon(94, 72, 94, 178, 181, 125,
                             outline=FG, fill="", width=5, joinstyle="round")
        
    def _draw_arrow(self, canvas, direction):
        canvas.delete("all")
        if direction == "left":
            points = [48, 8, 48, 24, 22, 24, 22, 40, 48, 40, 48, 56, 8, 32]
        else:
            points = [18, 8, 18, 24, 44, 24, 44, 40, 18, 40, 18, 56, 58, 32]
        canvas.create_polygon(points, outline=FG, fill="", width=3, joinstyle="miter")

    def _build_library(self):
        self.library = tk.Frame(self.root, bg="#080808")
        header = tk.Frame(self.library, bg="#080808")
        header.pack(fill="x", padx=35, pady=(28, 18))
        tk.Button(header, text="←  НАЗАД", command=self.toggle_library,
                  bg="#080808", fg="#aaaaaa", activebackground="#080808",
                  activeforeground=FG, bd=0, font=("Segoe UI", 10, "bold"),
                  cursor="hand2").pack(side="left")
        tk.Label(header, text="ВСЯ МУЗЫКА", bg="#080808", fg=FG,
                 font=("Segoe UI", 17, "bold")).pack(side="left", padx=28)
        tk.Button(header, text="＋ ДОБАВИТЬ", command=self.add_files,
                  bg="#080808", fg=FG, activebackground="#080808",
                  activeforeground="#bbbbbb", bd=0, font=("Segoe UI", 9, "bold"),
                  cursor="hand2").pack(side="right")

        search_wrap = tk.Frame(self.library, bg="#171717", padx=14, pady=10)
        search_wrap.pack(fill="x", padx=35, pady=(0, 18))
        tk.Label(search_wrap, text="⌕", bg="#171717", fg="#aaaaaa",
                 font=("Segoe UI", 16)).pack(side="left", padx=(0, 10))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._refresh_library())
        self.search_entry = tk.Entry(search_wrap, textvariable=self.search_var,
                                     bg="#171717", fg=FG, insertbackground=FG,
                                     relief="flat", font=("Segoe UI", 11))
        self.search_entry.pack(side="left", fill="x", expand=True)
        self.search_entry.insert(0, "")
        self.search_entry.bind("<Return>", lambda e: self._refresh_library())

        self.list_canvas = tk.Canvas(self.library, bg="#080808", highlightthickness=0)
        scroll = tk.Scrollbar(self.library, orient="vertical", command=self.list_canvas.yview)
        self.list_canvas.configure(yscrollcommand=scroll.set)
        self.list_canvas.pack(side="left", fill="both", expand=True, padx=(35, 0))
        scroll.pack(side="right", fill="y", padx=(0, 25))
        self.list_inner = tk.Frame(self.list_canvas, bg="#080808")
        self.list_window = self.list_canvas.create_window((0, 0), window=self.list_inner, anchor="nw")
        self.list_inner.bind("<Configure>", lambda e: self.list_canvas.configure(
            scrollregion=self.list_canvas.bbox("all")))
        self.list_canvas.bind("<Configure>", lambda e: self.list_canvas.itemconfigure(
            self.list_window, width=e.width))

    def toggle_library(self):
        if self.library_visible:
            self.library.pack_forget()
            self.main.pack(fill="both", expand=True)
            self.library_visible = False
        else:
            self.main.pack_forget()
            self.library.pack(fill="both", expand=True)
            self.library_visible = True
            self._refresh_library()
            self.search_entry.focus_set()

    def add_files(self):
        files = filedialog.askopenfilenames(
            title="Выбери музыку",
            filetypes=[("Аудиофайлы", "*.mp3 *.wav *.ogg *.flac"),
                       ("Все файлы", "*.*")]
        )
        known = set(self.tracks)
        added = 0
        for item in files:
            p = str(Path(item).resolve())
            if Path(p).suffix.lower() in SUPPORTED and p not in known:
                self.tracks.append(p)
                known.add(p)
                added += 1
        self._save_library()
        self._refresh_library()
        if added:
            if self.current_index < 0:
                self.current_index = 0
                self._show_track()
        elif files:
            messagebox.showinfo("Melody", "Выбранные файлы уже есть в библиотеке.")

    def _refresh_library(self):
        if not hasattr(self, "list_inner"):
            return
        for child in self.list_inner.winfo_children():
            child.destroy()
        q = self.search_var.get().strip().lower()
        results = [(i, p) for i, p in enumerate(self.tracks)
                   if q in Path(p).stem.lower()]
        if not results:
            tk.Label(self.list_inner,
                     text="Ничего не найдено" if q else "Музыки пока нет — добавь свои файлы",
                     bg="#080808", fg="#777777",
                     font=("Segoe UI", 11)).pack(pady=35)
        for index, path in results:
            active = index == self.current_index
            row = tk.Frame(self.list_inner, bg="#171717" if active else "#080808",
                           padx=10, pady=9, cursor="hand2")
            row.pack(fill="x", pady=3)
            art = self._get_cover(path, (58, 58))
            if art is not None:
                cover = tk.Label(row, image=art, bg="#171717")
                cover.image = art
            else:
                cover = tk.Label(row, text="♫", width=5, height=2,
                                 bg="#202020", fg="#bbbbbb",
                                 font=("Segoe UI", 18))
            cover.pack(side="left")
            title_box = tk.Frame(row, bg=row["bg"])
            title_box.pack(side="left", fill="x", expand=True, padx=16)
            tk.Label(title_box, text=Path(path).stem, bg=row["bg"], fg=FG,
                     font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x", pady=(5, 2))
            tk.Label(title_box, text="НАЖМИ, ЧТОБЫ ВОСПРОИЗВЕСТИ",
                     bg=row["bg"], fg="#666666",
                     font=("Segoe UI", 7), anchor="w").pack(fill="x")
            for w in (row, cover, title_box, *title_box.winfo_children()):
                w.bind("<Button-1>", lambda e, i=index: self.play_index(i))

    def _get_cover(self, path, size=(280, 280)):
        if not Image or not MutagenFile:
            return None
        cache_key = (path, size)
        if cache_key in self.cover_cache:
            return self.cover_cache[cache_key]
        try:
            audio = MutagenFile(path)
            raw = None
            if audio:
                # ID3 APIC (MP3)
                tags = getattr(audio, "tags", None)
                if tags:
                    for key in tags.keys():
                        frame = tags[key]
                        if getattr(frame, "mime", "").startswith("image/") and hasattr(frame, "data"):
                            raw = frame.data
                            break
                # FLAC picture blocks
                if raw is None and getattr(audio, "pictures", None):
                    raw = audio.pictures[0].data
            if raw:
                im = Image.open(io.BytesIO(raw)).convert("RGB")
                im.thumbnail(size, Image.Resampling.LANCZOS)
                canvas = Image.new("RGB", size, "#111111")
                x = (size[0] - im.width) // 2
                y = (size[1] - im.height) // 2
                canvas.paste(im, (x, y))
                photo = ImageTk.PhotoImage(canvas)
                self.cover_cache[cache_key] = photo
                return photo
        except Exception:
            pass
        return None

    def _show_track(self):
        if self.current_index < 0 or self.current_index >= len(self.tracks):
            self.song_title.config(text="Добавь свою музыку")
            self.artist_label.config(text="Твоя музыка — в одном месте")
            self.cover_label.config(image="", text="♫")
            self.cover_photo = None
            self._draw_play_button()
            return
        path = self.tracks[self.current_index]
        self.song_title.config(text=Path(path).stem)
        self.artist_label.config(text=Path(path).suffix[1:].upper())
        photo = self._get_cover(path, (360, 360))
        if photo:
            self.cover_photo = photo
            self.cover_label.config(image=photo, text="")
        else:
            self.cover_photo = None
            self.cover_label.config(image="", text="♫")
        self._draw_play_button()
        if self.library_visible:
            self._refresh_library()

    def play_index(self, index):
        self.current_index = index
        self.play_current()

    def play_current(self):
        if not pygame or self.current_index < 0 or self.current_index >= len(self.tracks):
            return
        path = self.tracks[self.current_index]
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            self.is_playing = True
            self.is_paused = False
            self.started_at = time.time()
            self.paused_at = 0
            self.duration = self._duration(path)
            self.seek_var.set(0)
            self._show_track()
        except Exception as exc:
            messagebox.showerror("Ошибка воспроизведения", str(exc))

    def _duration(self, path):
        if MutagenFile:
            try:
                audio = MutagenFile(path)
                return int(audio.info.length) if audio and audio.info else 0
            except Exception:
                pass
        if pygame:
            try:
                return int(pygame.mixer.Sound(path).get_length())
            except Exception:
                pass
        return 0

    def toggle_play(self):
        if not pygame:
            return
        if self.is_paused:
            pygame.mixer.music.unpause()
            self.started_at += time.time() - self.paused_at
            self.is_paused = False
            self.is_playing = True
        elif self.is_playing:
            pygame.mixer.music.pause()
            self.paused_at = time.time()
            self.is_paused = True
            self.is_playing = False
        elif self.tracks:
            if self.current_index < 0:
                self.current_index = 0
            self.play_current()
        else:
            messagebox.showinfo("Melody", "Сначала добавь музыку.")
        self._draw_play_button()

    def next_track(self):
        if self.tracks:
            self.current_index = (self.current_index + 1) % len(self.tracks)
            self.play_current()

    def previous_track(self):
        if self.tracks:
            self.current_index = (self.current_index - 1) % len(self.tracks)
            self.play_current()

    def _seek_press(self, event):
        self.dragging_seek = True

    def _seek_changed(self, value):
        pass

    def _seek_release(self, event):
        self.dragging_seek = False
        if pygame and self.duration > 0 and self.current_index >= 0:
            target = float(self.seek_var.get())
            try:
                pygame.mixer.music.set_pos(target)
                self.started_at = time.time() - target
            except Exception:
                pass

    def _tick(self):
        if pygame and self.current_index >= 0 and self.is_playing:
            if not pygame.mixer.music.get_busy():
                self.next_track()
            else:
                elapsed = max(0, int(time.time() - self.started_at))
                if not self.dragging_seek:
                    self.seek_var.set(min(elapsed, self.duration) if self.duration else elapsed)
                self.elapsed_label.config(text=self._fmt(elapsed))
                self.total_label.config(text=self._fmt(self.duration))
        self.root.after(400, self._tick)

    @staticmethod
    def _fmt(seconds):
        seconds = max(0, int(seconds))
        return f"{seconds // 60}:{seconds % 60:02d}"

    def _close(self):
        self._save_library()
        if pygame:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.quit()
            except Exception:
                pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = MelodyPlayer(root)
    root.mainloop()
