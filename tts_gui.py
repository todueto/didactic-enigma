import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import asyncio
import tempfile
import os

try:
    import edge_tts
except Exception as e:
    edge_tts = None

try:
    import pygame
    pygame_available = True
except Exception:
    pygame_available = False


def _open_with_system_player(path: str):
    try:
        if os.name == 'nt':
            os.startfile(path)
        elif sys.platform == 'darwin':
            os.system(f'open "{path}"')
        else:
            os.system(f'xdg-open "{path}"')
    except Exception:
        pass


def play_file(path: str):
    if pygame_available:
        try:
            # init mixer only once
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            return True
        except Exception:
            return False
    else:
        return False


VOICES = [
    "zh-CN-XiaoxiaoNeural",
    "zh-CN-YunxiNeural",
    "en-US-AriaNeural",
    "en-US-GuyNeural",
]


async def _synth_to_file_async(text: str, voice: str, filename: str):
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(filename)


def synth_to_file(text: str, voice: str, filename: str, on_done=None):
    try:
        asyncio.run(_synth_to_file_async(text, voice, filename))
        if on_done:
            on_done(None, filename)
    except Exception as e:
        if on_done:
            on_done(e, None)


class TTSApp:
    def __init__(self, root):
        self.root = root
        root.title("edge-tts 图形客户端")

        main = ttk.Frame(root, padding=12)
        main.grid(row=0, column=0, sticky="nsew")

        ttk.Label(main, text="输入要合成的文本:").grid(row=0, column=0, sticky="w")
        self.text = tk.Text(main, width=60, height=10)
        self.text.grid(row=1, column=0, columnspan=3, pady=6)
        self.text.insert("1.0", "欢迎使用 edge-tts 图形客户端。可以输入中文或英文文本进行合成。")

        ttk.Label(main, text="选择声音:").grid(row=2, column=0, sticky="w")
        self.voice_var = tk.StringVar(value=VOICES[0])
        self.voice_cb = ttk.Combobox(main, textvariable=self.voice_var, values=VOICES, width=30)
        self.voice_cb.grid(row=2, column=1, sticky="w")

        self.fetch_btn = ttk.Button(main, text="刷新声音列表", command=self.fetch_voices)
        self.fetch_btn.grid(row=2, column=2, sticky="e")

        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(main, textvariable=self.status_var).grid(row=4, column=0, columnspan=3, sticky="w", pady=(8,0))

        btn_frame = ttk.Frame(main)
        btn_frame.grid(row=3, column=0, columnspan=3, pady=8)

        ttk.Button(btn_frame, text="合成并播放", command=self.on_synth_and_play).grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="合成并保存为...", command=self.on_save_as).grid(row=0, column=1, padx=6)
        ttk.Button(btn_frame, text="清空", command=lambda: self.text.delete('1.0', tk.END)).grid(row=0, column=2, padx=6)
        ttk.Button(btn_frame, text="退出", command=root.quit).grid(row=0, column=3, padx=6)

    def set_status(self, txt: str):
        self.status_var.set(txt)

    def fetch_voices(self):
        if edge_tts is None:
            messagebox.showwarning("未安装", "未检测到 edge-tts 包，无法刷新声音列表。请先安装依赖。")
            return

        def worker():
            try:
                voices = asyncio.run(edge_tts.VoicesManager.create().get_voices())
                # voices is likely a list of dicts; extract names if possible
                names = []
                for v in voices:
                    if isinstance(v, dict) and 'ShortName' in v:
                        names.append(v['ShortName'])
                if names:
                    self.voice_cb['values'] = names
                    self.voice_var.set(names[0])
                    self.set_status("已刷新声音列表，共 %d 个" % len(names))
                else:
                    self.set_status("刷新完成，但未解析到声音名称，使用内置列表")
            except Exception as e:
                self.set_status("刷新失败: %s" % e)

        threading.Thread(target=worker, daemon=True).start()

    def on_synth_and_play(self):
        text = self.text.get('1.0', tk.END).strip()
        if not text:
            messagebox.showinfo("提示", "请输入要合成的文本。")
            return

        voice = self.voice_var.get().strip()
        if not voice:
            messagebox.showinfo("提示", "请选择或输入一个声音名称。")
            return

        if edge_tts is None:
            messagebox.showerror("错误", "未安装 edge-tts。请运行: pip install -r requirements.txt")
            return

        tmp = os.path.join(tempfile.gettempdir(), "edge_tts_output.mp3")
        self.set_status("合成中...")

        def on_done(err, filename):
            if err:
                self.set_status("合成失败: %s" % err)
                messagebox.showerror("错误", str(err))
                return
            self.set_status("合成完成: %s" % filename)
            # 尝试使用 pygame 播放，否则交给系统默认程序打开
            if play_file(filename):
                self.set_status("正在播放...")
                return
            # fallback: open with system default player
            try:
                _open_with_system_player(filename)
                self.set_status("已用系统默认程序打开文件")
            except Exception as e:
                messagebox.showinfo("完成", f"已生成文件: {filename}\n但无法直接播放: {e}")

        threading.Thread(target=lambda: synth_to_file(text, voice, tmp, on_done), daemon=True).start()

    def on_save_as(self):
        text = self.text.get('1.0', tk.END).strip()
        if not text:
            messagebox.showinfo("提示", "请输入要合成的文本。")
            return
        voice = self.voice_var.get().strip()
        if not voice:
            messagebox.showinfo("提示", "请选择或输入一个声音名称。")
            return
        out = filedialog.asksaveasfilename(defaultextension='.mp3', filetypes=[('MP3 文件', '*.mp3'), ('所有文件', '*.*')])
        if not out:
            return
        self.set_status("合成并保存到 %s" % out)

        def on_done(err, filename):
            if err:
                self.set_status("合成失败: %s" % err)
                messagebox.showerror("错误", str(err))
                return
            self.set_status("已保存: %s" % filename)
            messagebox.showinfo("完成", f"已保存到: {filename}")

        threading.Thread(target=lambda: synth_to_file(text, voice, out, on_done), daemon=True).start()


def main():
    root = tk.Tk()
    app = TTSApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
