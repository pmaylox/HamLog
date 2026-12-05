import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timezone
from pathlib import Path

DATA = Path.home() / ".8n-hamlog"
DATA.mkdir(exist_ok=True)
db = sqlite3.connect(DATA / "hamlog.sqlite3")
db.execute("""CREATE TABLE IF NOT EXISTS qso (
 id INTEGER PRIMARY KEY, utc TEXT NOT NULL, callsign TEXT NOT NULL,
 frequency_mhz REAL NOT NULL CHECK(frequency_mhz > 0),
 mode TEXT NOT NULL, notes TEXT NOT NULL DEFAULT ''
)""")
db.commit()

root = tk.Tk()
root.title("8N HamLog v0.1 — Rose Rock Technologies")
root.geometry("900x550")
frame = ttk.Frame(root, padding=16)
frame.pack(fill="both", expand=True)
ttk.Label(frame, text="8N HamLog", font=("Arial", 24, "bold")).pack(anchor="w")
form = ttk.Frame(frame)
form.pack(fill="x", pady=12)
fields = {}
for i, name in enumerate(("Call sign", "Frequency MHz", "Mode", "Notes")):
    ttk.Label(form, text=name).grid(row=i, column=0, sticky="w")
    entry = ttk.Entry(form, width=50)
    entry.grid(row=i, column=1, sticky="ew", padx=8, pady=3)
    fields[name] = entry
form.columnconfigure(1, weight=1)
fields["Mode"].insert(0, "FM")
columns = ("UTC", "Call sign", "MHz", "Mode", "Notes")
table = ttk.Treeview(frame, columns=columns, show="headings")
for col in columns:
    table.heading(col, text=col)
    table.column(col, width=140)
def refresh():
    table.delete(*table.get_children())
    for row in db.execute("SELECT utc,callsign,frequency_mhz,mode,notes FROM qso ORDER BY id DESC"):
        table.insert("", "end", values=row)
def save():
    try:
        import math
        call = fields["Call sign"].get().strip().upper()
        freq = float(fields["Frequency MHz"].get())
        mode = fields["Mode"].get().strip().upper()
        if not call or not mode or not math.isfinite(freq) or freq <= 0:
            raise ValueError("Enter a call sign, positive frequency and mode.")
        db.execute("INSERT INTO qso(utc,callsign,frequency_mhz,mode,notes) VALUES(?,?,?,?,?)",
                   (datetime.now(timezone.utc).isoformat(timespec="seconds"), call, freq, mode, fields["Notes"].get()))
        db.commit()
    except (ValueError, sqlite3.Error) as exc:
        db.rollback()
        messagebox.showerror("Unable to save", str(exc))
        return
    refresh()
    fields["Call sign"].delete(0, "end")
    fields["Notes"].delete(0, "end")
ttk.Button(frame, text="Save QSO", command=save).pack(anchor="w", pady=5)
table.pack(fill="both", expand=True)
refresh()
def close():
    db.close()
    root.destroy()
root.protocol("WM_DELETE_WINDOW", close)
root.mainloop()
