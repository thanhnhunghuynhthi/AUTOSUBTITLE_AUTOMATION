import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from engine import ROOT, Engine

NAVY, TEAL, BG, INK = "#112841", "#00776c", "#eef3f8", "#17324c"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AutoSubtitle  •  Quản lý phụ đề")
        self.geometry("980x710")
        self.minsize(810, 610)
        self.configure(bg=BG)
        self.option_add("*Font", "{Segoe UI} 10")
        self.events = queue.Queue()
        self.engine = None
        self.closing = False
        self.controls = []
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", rowheight=30, borderwidth=0, foreground=INK, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background="#e3ebf4", foreground=INK,
                        font=("Segoe UI", 10, "bold"), relief="flat", padding=5)
        style.configure("TCombobox", padding=5)
        head = tk.Frame(self, bg=NAVY, padx=24, pady=15)
        head.pack(fill="x")
        self.label(head, "AutoSubtitle", 20, "white").pack(side="left")
        self.status = self.label(head, "", 11, "#77efce")
        self.status.pack(side="left", padx=25)
        self.toggle = self.button(head, "Dừng Automation", self.switch)
        self.toggle.pack(side="right")
        box = tk.Frame(self, bg="white", padx=16, pady=10)
        box.pack(fill="x", padx=22, pady=(16, 0))
        box.columnconfigure(1, weight=1)
        self.paths = [tk.StringVar(value=str(ROOT / name)) for name in ("input", "output")]
        for i, title in enumerate(("Đầu vào", "Đầu ra")):
            self.label(box, title).grid(row=i, column=0, sticky="w")
            entry = ttk.Entry(box, textvariable=self.paths[i], state="readonly")
            entry.grid(row=i, column=1, sticky="ew", padx=12, ipady=4)
            entry.xview_moveto(1)
            b = self.button(box, "Chọn…", lambda j=i: self.choose(j), "#355372")
            b.grid(row=i, column=2, pady=3)
            self.controls.append(b)
        options = tk.Frame(box, bg="white")
        options.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(9, 2))
        for title, values in [("Ngôn ngữ", ("Tiếng Việt", "Tự nhận diện")),
                              ("Phụ đề", ("Tiêu chuẩn", "Chữ lớn"))]:
            self.label(options, title).pack(side="left")
            cb = ttk.Combobox(options, values=values, width=14, state="readonly")
            cb.current(0)
            cb.pack(side="left", padx=(10, 20))
            self.controls.append(cb)
        self.button(options, "Mở thư mục kết quả", self.open_output).pack(side="right")
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=22, pady=10)
        self.label(bar, "Hàng đợi video", 13).pack(side="left")
        self.bad = self.label(bar, "Thất bại   0", 11, "#ad3737")
        self.bad.pack(side="right")
        self.good = self.label(bar, "Thành công   0", 11, TEAL)
        self.good.pack(side="right", padx=22)
        table = tk.Frame(self)
        table.pack(fill="both", expand=True, padx=22)
        self.rows = ttk.Treeview(table, columns=("file","step","progress"), show="headings", height=5)
        for key, title, size in zip(self.rows["columns"], ("Video","Công đoạn","Tiến trình"),(380,220,150)):
            self.rows.heading(key, text=title, anchor="w")
            self.rows.column(key, width=size)
        scroll = ttk.Scrollbar(table, command=self.rows.yview)
        scroll.pack(side="right", fill="y")
        self.rows.configure(yscrollcommand=scroll.set)
        self.rows.pack(fill="both", expand=True)
        for key, color in [("Hoàn tất", TEAL), ("Thất bại", "#ad3737"), ("Bỏ qua bản trùng", "#67788c")]:
            self.rows.tag_configure(key, foreground=color)
        self.label(self, "Nhật ký hoạt động", 12).pack(anchor="w", padx=22, pady=8)
        self.console = tk.Text(self, height=7, bg=NAVY, fg="#d8eef3", font=("Consolas", 10),
                               relief="flat", padx=12, pady=8, wrap="word", state="disabled")
        self.console.pack(fill="x", padx=22, pady=(0, 16))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(80, self.poll)
        self.switch()

    def label(self, parent, title, size=10, color=INK):
        return tk.Label(parent, text=title, bg=parent["bg"], fg=color,
                        font=("Segoe UI", size, "bold"))

    def button(self, parent, title, command, color=TEAL):
        return tk.Button(parent, text=title, command=command, bg=color, fg="white",
                         activebackground="#126058", activeforeground="white",
                         relief="flat", padx=13, pady=4, cursor="hand2")

    def open_output(self):
        os.startfile(self.paths[1].get())

    def choose(self, i):
        path = filedialog.askdirectory(initialdir=self.paths[i].get())
        if path:
            self.paths[i].set(path)

    def switch(self):
        if self.engine:
            self.engine.stop.set()
            self.engine.wake.set()
            self.toggle.configure(state="disabled")
            self.status.configure(text="●  Đang dừng")
            return
        self.rows.delete(*self.rows.get_children())
        self.engine = Engine(*(ROOT / p.get() for p in self.paths),
                             None if self.controls[2].current() else "vi",
                             bool(self.controls[3].current()),
                             lambda *args: self.events.put(args))
        for control in self.controls:
            control.configure(state="disabled")
        self.toggle.configure(text="Dừng Automation")
        self.status.configure(text="●  Đang khởi động")
        threading.Thread(target=self.engine.run, daemon=True).start()

    def close(self):
        if self.engine:
            self.closing = True
            self.switch()
        else:
            self.destroy()

    def poll(self):
        while not self.events.empty():
            kind, *data = self.events.get()
            if kind == "log":
                self.console.configure(state="normal")
                self.console.insert("end", data[0] + "\n")
                self.console.delete("1.0", "end-501lines")
                self.console.see("end")
                self.console.configure(state="disabled")
            elif kind == "counts":
                self.good.configure(text=f"Thành công   {data[0]}")
                self.bad.configure(text=f"Thất bại   {data[1]}")
            elif kind == "ready":
                self.status.configure(text="●  Đang theo dõi")
            elif kind == "row":
                name, step, pct = data
                if not self.rows.exists(name):
                    self.rows.insert("", "end", iid=name)
                self.rows.item(name, values=(name, step, f"{pct}%"), tags=(step,))
                self.rows.see(name)
            elif kind == "off":
                self.engine = None
                if self.closing:
                    self.destroy()
                    return
                self.status.configure(text="●  Đã dừng")
                self.toggle.configure(text="Bật Automation", state="normal")
                for c in self.controls:
                    c.configure(state="readonly" if isinstance(c, ttk.Combobox) else "normal")
        self.after(100, self.poll)


if __name__ == "__main__":
    App().mainloop()

