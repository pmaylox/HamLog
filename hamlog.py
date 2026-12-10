import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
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
if "service" not in {row[1] for row in db.execute("PRAGMA table_info(qso)")}:
    db.execute("ALTER TABLE qso ADD COLUMN service TEXT NOT NULL DEFAULT 'Unclassified'")
db.execute("CREATE TABLE IF NOT EXISTS station_profile (service TEXT PRIMARY KEY, callsign TEXT NOT NULL DEFAULT '')")
db.execute("""CREATE TABLE IF NOT EXISTS repeater (
 id INTEGER PRIMARY KEY, service TEXT NOT NULL, name TEXT NOT NULL,
 output_mhz REAL NOT NULL, input_mhz REAL NOT NULL,
 tone TEXT NOT NULL DEFAULT '', location TEXT NOT NULL DEFAULT '',
 notes TEXT NOT NULL DEFAULT ''
)""")
db.commit()

root = tk.Tk()
root.title("8N HamLog v0.4 — Rose Rock Technologies")
root.geometry("1100x700")
root.minsize(850, 600)
style = ttk.Style(root)
style.theme_use("clam")
style.configure(".", background="#252a32", foreground="#eeeeee", fieldbackground="#353c46")
style.configure("Treeview", background="#353c46", foreground="#eeeeee", fieldbackground="#353c46")
style.map("Treeview", background=[("selected", "#841617")])
root.configure(background="#252a32")
tabs = ttk.Notebook(root)
tabs.pack(fill="both", expand=True)
frame = ttk.Frame(tabs, padding=16)
tabs.add(frame, text="Log")
repeaters = ttk.Frame(tabs, padding=16)
tabs.add(repeaters, text="Repeaters")
ttk.Label(frame, text="8N HamLog", font=("Arial", 24, "bold")).pack(anchor="w")
ttk.Label(frame, text="Amateur Radio & GMRS Communications Management").pack(anchor="w")
service = tk.StringVar(value="Amateur Radio")
profile = tk.StringVar()
filter_service = tk.StringVar(value="All")
controls = ttk.Frame(frame)
controls.pack(fill="x")
modebar = ttk.Frame(frame)
modebar.pack(fill="x", before=controls, pady=10)
for name, color in (("Amateur Radio", "#245b91"), ("GMRS", "#841617")):
    tk.Radiobutton(modebar, text=name, variable=service, value=name,
                   indicatoron=False, font=("Arial", 15, "bold"),
                   bg="#353c46", fg="white", selectcolor=color,
                   activebackground=color, activeforeground="white",
                   padx=18, pady=10).pack(side="left", expand=True, fill="x", padx=3)
banner = tk.Label(frame, font=("Arial", 12, "bold"), fg="white", pady=6)
banner.pack(fill="x", before=controls)
ttk.Label(controls, text="Station call sign").pack(side="left", padx=5)
ttk.Entry(controls, textvariable=profile, width=14).pack(side="left")
def save_profile():
    if service.get() not in ("Amateur Radio", "GMRS"):
        messagebox.showerror("Profile", "Select a radio service.")
        return
    with db:
        db.execute("INSERT INTO station_profile VALUES (?,?) ON CONFLICT(service) DO UPDATE SET callsign=excluded.callsign", (service.get(), profile.get().strip().upper()))
def load_profile(*_):
    row = db.execute("SELECT callsign FROM station_profile WHERE service=?", (service.get(),)).fetchone()
    profile.set(row[0] if row else "")
service.trace_add("write", load_profile)
load_profile()
ttk.Button(controls, text="Save profile", command=save_profile).pack(side="left")
ttk.Label(controls, text="View").pack(side="left", padx=5)
ttk.Combobox(controls, textvariable=filter_service, values=("All", "Amateur Radio", "GMRS", "Unclassified"), state="readonly", width=15).pack(side="left")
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
preset = tk.StringVar()
preset_label = ttk.Label(form, text="Frequency preset")
preset_label.grid(row=4, column=0, sticky="w")
preset_box = ttk.Combobox(form, textvariable=preset, state="readonly", width=45)
preset_box.grid(row=4, column=1, sticky="ew", padx=8, pady=3)
gmrs = {f"CH {i+1:02d}": 462.5625+i*0.025 for i in range(7)}
gmrs.update({f"CH {i+8:02d}": 467.5625+i*0.025 for i in range(7)})
gmrs.update({f"CH {i+15:02d}": 462.550+i*0.025 for i in range(8)})
ham = {"2m simplex":146.520, "70cm simplex":446.000}
def apply_preset(_):
    choices = gmrs if service.get()=="GMRS" else ham
    if preset.get() in choices:
        fields["Frequency MHz"].delete(0,"end")
        fields["Frequency MHz"].insert(0,f"{choices[preset.get()]:.4f}")
        fields["Mode"].delete(0,"end")
        fields["Mode"].insert(0,"FM")
preset_box.bind("<<ComboboxSelected>>", apply_preset)
def update_service_ui(*_):
    current = service.get()
    color = "#841617" if current=="GMRS" else "#245b91" if current=="Amateur Radio" else "#555555"
    banner.configure(bg=color, text=current.upper() + " — " + ("Channel logging" if current=="GMRS" else "Band and frequency logging" if current=="Amateur Radio" else "Select service to classify contact"))
    preset.set("")
    preset_label.configure(text="GMRS channel" if current=="GMRS" else "Amateur simplex preset")
    preset_box.configure(values=list(gmrs if current=="GMRS" else ham if current=="Amateur Radio" else {}))
service.trace_add("write", update_service_ui)
update_service_ui()
search = tk.StringVar()
ttk.Label(frame, text="Search call sign or notes").pack(anchor="w")
ttk.Entry(frame, textvariable=search).pack(fill="x")
editing = None
columns = ("Service", "UTC", "Call sign", "MHz", "Mode", "Notes")
table = ttk.Treeview(frame, columns=columns, show="headings")
for col in columns:
    table.heading(col, text=col)
    table.column(col, width=140)
table.tag_configure("GMRS", foreground="#fdf9d8")
table.tag_configure("Amateur Radio", foreground="#a9d5ff")
def refresh():
    table.delete(*table.get_children())
    term = "%" + search.get() + "%"
    for row in db.execute("SELECT id,service,utc,callsign,frequency_mhz,mode,notes FROM qso WHERE (callsign LIKE ? OR notes LIKE ?) AND (? = 'All' OR service = ?) ORDER BY id DESC", (term, term, filter_service.get(), filter_service.get())):
        table.insert("", "end", iid=str(row[0]), values=row[1:], tags=(row[1],))
def save():
    global editing
    try:
        import math
        call = fields["Call sign"].get().strip().upper()
        freq = float(fields["Frequency MHz"].get())
        mode = fields["Mode"].get().strip().upper()
        if not call or not mode or not math.isfinite(freq) or freq <= 0:
            raise ValueError("Enter a call sign, positive frequency and mode.")
        if service.get() not in ("Amateur Radio", "GMRS"):
            raise ValueError("Select a radio service.")
        if editing is None:
            db.execute("INSERT INTO qso(utc,callsign,frequency_mhz,mode,notes,service) VALUES(?,?,?,?,?,?)",
                       (datetime.now(timezone.utc).isoformat(timespec="seconds"), call, freq, mode, fields["Notes"].get(), service.get()))
        else:
            db.execute("UPDATE qso SET callsign=?,frequency_mhz=?,mode=?,notes=?,service=? WHERE id=?",
                       (call, freq, mode, fields["Notes"].get(), service.get(), editing))
        db.commit()
    except (ValueError, sqlite3.Error) as exc:
        db.rollback()
        messagebox.showerror("Unable to save", str(exc))
        return
    cancel_edit()
    refresh()

def cancel_edit():
    global editing
    editing = None
    save_button.configure(text="Save QSO")
    for name in ("Call sign", "Notes"):
        fields[name].delete(0, "end")

def edit():
    global editing
    selected = table.selection()
    if not selected:
        return
    editing = int(selected[0])
    row = db.execute("SELECT callsign,frequency_mhz,mode,notes,service FROM qso WHERE id=?", (editing,)).fetchone()
    service.set(row[4] if row[4] != "Unclassified" else "")
    for entry, value in zip(fields.values(), row[:4]):
        entry.delete(0, "end")
        entry.insert(0, str(value))
    save_button.configure(text="Save changes")

def backup():
    path = filedialog.asksaveasfilename(defaultextension=".sqlite3", filetypes=[("SQLite backup", "*.sqlite3")])
    if not path:
        return
    if Path(path).resolve() == (DATA / "hamlog.sqlite3").resolve():
        messagebox.showerror("Backup", "Choose a different file.")
        return
    try:
        with sqlite3.connect(path) as target:
            db.backup(target)
        messagebox.showinfo("Backup", "Database backup completed.")
    except sqlite3.Error as exc:
        messagebox.showerror("Backup failed", str(exc))

bar = ttk.Frame(frame)
bar.pack(fill="x", pady=8)
save_button = ttk.Button(bar, text="Save QSO", command=save)
save_button.pack(side="left")
for label, action in (("Edit selected", edit), ("Cancel edit", cancel_edit), ("Backup database", backup)):
    ttk.Button(bar, text=label, command=action).pack(side="left", padx=5)
search.trace_add("write", lambda *_: refresh())
filter_service.trace_add("write", lambda *_: refresh())
table.pack(fill="both", expand=True)
refresh()
def close():
    db.close()
    root.destroy()
repeater_columns = ("Service", "Name", "Output MHz", "Input MHz", "Tone", "Location", "Notes")
repeater_bar = ttk.Frame(repeaters)
repeater_bar.pack(fill="x", pady=8)
repeater_table = ttk.Treeview(repeaters, columns=repeater_columns, show="headings")
for col in repeater_columns:
    repeater_table.heading(col, text=col)
    repeater_table.column(col, width=115)
def refresh_repeaters():
    repeater_table.delete(*repeater_table.get_children())
    for row in db.execute("SELECT id,service,name,output_mhz,input_mhz,tone,location,notes FROM repeater ORDER BY service,name"):
        repeater_table.insert("", "end", iid=str(row[0]), values=row[1:])
def add_repeater():
    import math
    dialog = tk.Toplevel(root)
    dialog.title("Add New Repeater")
    dialog.transient(root)
    dialog.grab_set()
    entries = {}
    for i, name in enumerate(repeater_columns):
        ttk.Label(dialog, text=name).grid(row=i, column=0, padx=10, pady=5, sticky="w")
        if name == "Service":
            entry = ttk.Combobox(dialog, values=("Amateur Radio", "GMRS"), state="readonly")
            entry.set(service.get() if service.get() in ("Amateur Radio", "GMRS") else "Amateur Radio")
        else:
            entry = ttk.Entry(dialog, width=36)
        entry.grid(row=i, column=1, padx=10, pady=5, sticky="ew")
        entries[name] = entry
    def save_repeater():
        try:
            values = [entries[k].get().strip() for k in repeater_columns]
            output, input_freq = float(values[2]), float(values[3])
            if not values[1] or not all(math.isfinite(f) and f > 0 for f in (output, input_freq)):
                raise ValueError("Enter a name and positive input/output frequencies.")
            with db:
                db.execute("INSERT INTO repeater(service,name,output_mhz,input_mhz,tone,location,notes) VALUES(?,?,?,?,?,?,?)",
                           (values[0], values[1], output, input_freq, *values[4:]))
        except (ValueError, sqlite3.Error) as exc:
            messagebox.showerror("Unable to save repeater", str(exc), parent=dialog)
            return
        refresh_repeaters()
        dialog.destroy()
    ttk.Button(dialog, text="Save Repeater", command=save_repeater).grid(row=7, column=0, padx=10, pady=10)
    ttk.Button(dialog, text="Cancel", command=dialog.destroy).grid(row=7, column=1, padx=10, pady=10)
    entries["Name"].focus_set()
ttk.Button(repeater_bar, text="+ Add New Repeater", command=add_repeater).pack(side="left")
scroll = ttk.Scrollbar(repeaters, orient="vertical", command=repeater_table.yview)
scroll.pack(side="right", fill="y")
repeater_table.configure(yscrollcommand=scroll.set)
repeater_table.pack(fill="both", expand=True)
refresh_repeaters()
root.protocol("WM_DELETE_WINDOW", close)
root.mainloop()
