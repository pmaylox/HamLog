import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, timezone
from pathlib import Path
import sys
import hashlib
import webbrowser
import time
import struct
import json
import os
import shutil
import subprocess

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
# PyInstaller's bundled icon is also used for the running window.
BUNDLED = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
try:
    root.iconbitmap(default=str(BUNDLED / "hamlog.ico"))
except tk.TclError:
    # A source checkout or non-Windows platform may not have a Windows icon.
    pass
root.title("8N HamLog v0.4 — Rose Rock Technologies")
root.geometry("1100x700")
root.minsize(850, 600)
style = ttk.Style(root)
style.theme_use("clam")
style.configure(".", background="#252a32", foreground="#eeeeee", fieldbackground="#353c46")
style.configure("Treeview", background="#353c46", foreground="#eeeeee", fieldbackground="#353c46")
style.map("Treeview", background=[("selected", "#841617")])
# Approved gold navigation/action controls; retain the existing layout and red GMRS service.
GOLD, GOLD_ACTIVE, GOLD_TEXT = "#c5a253", "#efd18a", "#17130c"
style.configure("TNotebook", background="#252a32", bordercolor="#353c46")
style.configure("TNotebook.Tab", background=GOLD, foreground=GOLD_TEXT,
                lightcolor="#e0c17a", darkcolor="#98732f", bordercolor="#98732f")
style.map("TNotebook.Tab",
          background=[("disabled", "#706956"), ("selected", GOLD_ACTIVE), ("active", "#e0c17a"), ("!disabled", GOLD)],
          foreground=[("disabled", "#ddd4bd"), ("!disabled", GOLD_TEXT)])
style.configure("TButton", background=GOLD, foreground=GOLD_TEXT, bordercolor="#98732f",
                lightcolor="#e0c17a", darkcolor="#98732f")
style.map("TButton", background=[("disabled", "#706956"), ("pressed", "#ad873c"), ("active", GOLD_ACTIVE), ("!disabled", GOLD)],
          foreground=[("disabled", "#ddd4bd"), ("!disabled", GOLD_TEXT)])
root.configure(background="#252a32")
tabs = ttk.Notebook(root)
tabs.pack(fill="both", expand=True)
frame = ttk.Frame(tabs, padding=16)
tabs.add(frame, text="Log")
training = ttk.Frame(tabs, padding=16)
tabs.add(training, text="Training")
ttk.Label(training, text="8N HamLog Training", font=("Arial", 24, "bold")).pack(anchor="w")
ttk.Label(training, text="CW / Morse · DMR · D-STAR · Radio Basics").pack(anchor="w", pady=(6, 12))
ttk.Label(training, text="The practice page opens in your browser and works offline. The mouse key uses left click for a dit and right click for a dah. Training does not transmit, program radios, or access your logs.", wraplength=680, justify="left").pack(anchor="w", pady=(0, 12))
def windows_browser_candidates():
    # Explicit browser executables, not .html's potentially non-browser file association.
    installations = (
        ("msedge.exe", Path("Microsoft/Edge/Application/msedge.exe")),
        ("chrome.exe", Path("Google/Chrome/Application/chrome.exe")),
        ("firefox.exe", Path("Mozilla Firefox/firefox.exe")),
    )
    seen = set()
    for executable, relative in installations:
        candidates = []
        try:
            import winreg
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
                    try:
                        with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths" + chr(92) + executable,
                                            0, winreg.KEY_READ | view) as key:
                            candidates.append(Path(str(winreg.QueryValueEx(key, "")[0]).strip('"')))
                    except OSError:
                        pass
        except ImportError:
            pass
        for env in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            prefix = os.environ.get(env)
            if prefix:
                candidates.append(Path(prefix) / relative)
        found = shutil.which(executable)
        if found:
            candidates.append(Path(found))
        for path in candidates:
            identity = str(path).casefold()
            if identity not in seen and path.is_file() and path.name.casefold() == executable:
                seen.add(identity)
                yield path
def launch_training_browser(target):
    url = target.resolve().as_uri()
    if sys.platform != "win32":
        return webbrowser.open(url)
    for executable in windows_browser_candidates():
        try:
            subprocess.Popen([str(executable), url], shell=False)
            return True
        except OSError:
            continue
    selected = filedialog.askopenfilename(
        title="Select Edge, Chrome, or Firefox to open Training",
        filetypes=[("Browser executable", "msedge.exe chrome.exe firefox.exe"), ("Executables", "*.exe")])
    if not selected:
        return False
    if Path(selected).name.casefold() not in ("msedge.exe", "chrome.exe", "firefox.exe"):
        messagebox.showinfo("HamLog Training", "Please select Edge, Chrome or Firefox, not a text editor.")
        return False
    subprocess.Popen([selected, url], shell=False)
    return True
def open_training():
    try:
        payload = (BUNDLED / "desktop-training.html").read_bytes()
        folder = DATA / "training"
        folder.mkdir(exist_ok=True)
        target = folder / ("training-" + hashlib.sha256(payload).hexdigest()[:12] + ".html")
        if not target.exists():
            target.write_bytes(payload)
        if not launch_training_browser(target):
            messagebox.showinfo("HamLog Training", f"Open Edge or Chrome, then press Ctrl+O and select this offline file:\n{target}")
    except OSError as exc:
        messagebox.showerror("HamLog Training", str(exc))
ttk.Button(training, text="Open offline Training", command=open_training).pack(anchor="w")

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

# Phase 4A: independent, service-specific contact directory.
db.execute("""CREATE TABLE IF NOT EXISTS contact_directory (
 service TEXT NOT NULL, callsign TEXT NOT NULL, name TEXT NOT NULL DEFAULT '',
 location TEXT NOT NULL DEFAULT '', dtmf TEXT NOT NULL DEFAULT '',
 notes TEXT NOT NULL DEFAULT '', PRIMARY KEY(service,callsign)
)""")
db.commit()
directory = ttk.Frame(tabs, padding=16)
tabs.add(directory, text="Callsign Directory")
directory_service = tk.StringVar(value="Amateur Radio")
ttk.Combobox(directory, textvariable=directory_service, values=("Amateur Radio","GMRS"), state="readonly").pack(anchor="w")
directory_fields = {}
for label in ("Callsign","Name","Location","DTMF ID","Notes"):
    line = ttk.Frame(directory)
    line.pack(fill="x", pady=3)
    ttk.Label(line, text=label, width=14).pack(side="left")
    entry = ttk.Entry(line)
    entry.pack(side="left", fill="x", expand=True)
    directory_fields[label] = entry
directory_table = ttk.Treeview(directory, columns=tuple(directory_fields), show="headings")
for label in directory_fields:
    directory_table.heading(label, text=label)
    directory_table.column(label, width=140)
def directory_refresh(*_):
    directory_table.delete(*directory_table.get_children())
    for record in db.execute("SELECT callsign,name,location,dtmf,notes FROM contact_directory WHERE service=? ORDER BY callsign", (directory_service.get(),)):
        directory_table.insert("", "end", values=record)
def directory_save():
    values = [entry.get().strip() for entry in directory_fields.values()]
    values[0] = values[0].upper()
    if not values[0]:
        messagebox.showerror("Directory", "Enter a callsign.")
        return
    try:
        with db:
            db.execute("""INSERT INTO contact_directory VALUES (?,?,?,?,?,?)
                ON CONFLICT(service,callsign) DO UPDATE SET name=excluded.name,
                location=excluded.location,dtmf=excluded.dtmf,notes=excluded.notes""",
                (directory_service.get(), *values))
    except sqlite3.Error as exc:
        messagebox.showerror("Directory", str(exc))
        return
    directory_refresh()
def directory_select(_=None):
    selected = directory_table.selection()
    if selected:
        for entry, value in zip(directory_fields.values(), directory_table.item(selected[0], "values")):
            entry.delete(0, "end")
            entry.insert(0, value)
def directory_use():
    selected = directory_table.selection()
    if not selected:
        return
    if editing is not None:
        messagebox.showinfo("Directory", "Finish or cancel the current log edit first.")
        return
    call = directory_table.item(selected[0], "values")[0]
    service.set(directory_service.get())
    fields["Call sign"].delete(0, "end")
    fields["Call sign"].insert(0, call)
    tabs.select(frame)
def directory_switch(*_):
    for entry in directory_fields.values():
        entry.delete(0, "end")
    directory_refresh()
directory_service.trace_add("write", directory_switch)
directory_table.bind("<<TreeviewSelect>>", directory_select)
buttons = ttk.Frame(directory)
buttons.pack(fill="x", pady=8)
ttk.Button(buttons, text="Save / Update Contact", command=directory_save).pack(side="left")
ttk.Button(buttons, text="Use in Log", command=directory_use).pack(side="left", padx=8)
ttk.Button(buttons, text="Clear Form", command=directory_switch).pack(side="left")
directory_table.pack(fill="both", expand=True)
directory_refresh()


# Phase 4C: offline navigation calculator.
import math
navigation = ttk.Frame(tabs, padding=16)
tabs.add(navigation, text="Distance / Grid")
nav_entries = []
for label in ("My latitude", "My longitude", "Remote latitude", "Remote longitude"):
    ttk.Label(navigation, text=label).pack(anchor="w")
    entry = ttk.Entry(navigation)
    entry.pack(anchor="w", fill="x", pady=4)
    nav_entries.append(entry)
nav_result = tk.StringVar()
def maidenhead(lat, lon):
    x, y = min(lon+180,359.999999999), min(lat+90,179.999999999)
    return (chr(65+int(x//20))+chr(65+int(y//10))
        +str(int(x%20//2))+str(int(y%10))
        +chr(97+min(23,int(x%2*12)))+chr(97+min(23,int(y%1*24))))
def calculate_navigation():
    try:
        a,b,c,d = [float(e.get()) for e in nav_entries]
        if not all(math.isfinite(v) and abs(v)<=limit for v,limit in zip((a,b,c,d),(90,180,90,180))):
            raise ValueError("Coordinates out of range.")
        p,q,dl = map(math.radians,(a,c,d-b))
        h = max(0,min(1,math.sin((q-p)/2)**2+math.cos(p)*math.cos(q)*math.sin(dl/2)**2))
        km = 12742*math.asin(math.sqrt(h))
        angle = math.degrees(math.atan2(math.sin(dl)*math.cos(q),math.cos(p)*math.sin(q)-math.sin(p)*math.cos(q)*math.cos(dl)))%360
        bearing = "Undefined" if h<1e-15 or 1-h<1e-15 or abs(a)==90 else f"{angle:.1f}°"
        nav_result.set(f"Distance: {km/1.609344:.2f} mi / {km:.2f} km\nInitial true bearing: {bearing}\nMy grid: {maidenhead(a,b)}\nRemote grid: {maidenhead(c,d)}")
    except ValueError as exc:
        nav_result.set("")
        messagebox.showerror("Coordinates",str(exc))
ttk.Button(navigation,text="Calculate",command=calculate_navigation).pack(anchor="w",pady=8)
ttk.Label(navigation,textvariable=nav_result).pack(anchor="w")
ttk.Label(navigation,text="Great-circle distance; not predicted radio range.").pack(anchor="w")


# Phase 4D: offline channel organization.
db.execute("""CREATE TABLE IF NOT EXISTS channel_zone (
 service TEXT NOT NULL, zone TEXT COLLATE NOCASE NOT NULL,
 name TEXT COLLATE NOCASE NOT NULL, frequency REAL NOT NULL CHECK(frequency>0),
 notes TEXT NOT NULL DEFAULT '', PRIMARY KEY(service,zone,name))""")
db.commit()
zones = ttk.Frame(tabs,padding=16)
tabs.add(zones,text="Channel Zones")
zone_service = tk.StringVar(value="GMRS")
ttk.Combobox(zones,textvariable=zone_service,values=("GMRS","Amateur Radio"),state="readonly").pack(anchor="w")
zone_entries = []
for label in ("Zone","Channel name","Receive MHz","Notes"):
    ttk.Label(zones,text=label).pack(anchor="w")
    entry=ttk.Entry(zones)
    entry.pack(fill="x")
    zone_entries.append(entry)
zone_filter=tk.StringVar()
ttk.Label(zones,text="Filter zone").pack(anchor="w")
ttk.Entry(zones,textvariable=zone_filter).pack(fill="x")
zone_table=ttk.Treeview(zones,columns=("Zone","Name","MHz","Notes"),show="headings")
for col in ("Zone","Name","MHz","Notes"):
    zone_table.heading(col,text=col)
def zone_refresh(*_):
    zone_table.delete(*zone_table.get_children())
    for row in db.execute("SELECT zone,name,frequency,notes FROM channel_zone WHERE service=? ORDER BY zone,name",(zone_service.get(),)):
        if zone_filter.get().lower() in row[0].lower():
            zone_table.insert("","end",values=row)
def zone_save():
    try:
        zone,name,freq,notes=[e.get().strip() for e in zone_entries]
        freq=float(freq)
        if not zone or not name or not math.isfinite(freq) or freq<=0:
            raise ValueError("Enter zone, channel and positive frequency.")
        with db:
            db.execute("""INSERT INTO channel_zone VALUES(?,?,?,?,?)
            ON CONFLICT(service,zone,name) DO UPDATE SET frequency=excluded.frequency,notes=excluded.notes""",(zone_service.get(),zone,name,freq,notes))
        zone_refresh()
    except (ValueError,sqlite3.Error) as exc:
        messagebox.showerror("Channel zone",str(exc))
def zone_select(_):
    selected=zone_table.selection()
    if selected:
        for e,v in zip(zone_entries,zone_table.item(selected[0],"values")):
            e.delete(0,"end")
            e.insert(0,v)
def zone_switch(*_):
    for e in zone_entries:
        e.delete(0,"end")
    zone_refresh()
zone_service.trace_add("write",zone_switch)
zone_filter.trace_add("write",zone_refresh)
zone_table.bind("<<TreeviewSelect>>",zone_select)
ttk.Button(zones,text="Save / Update Channel",command=zone_save).pack(anchor="w",pady=5)
ttk.Label(zones,text="Offline receive-frequency reference only. No radio writes.").pack(anchor="w")
zone_table.pack(fill="both",expand=True)
zone_refresh()


# Phase 4E: manual APRS position review, no radio transmission.
import re
db.execute("""CREATE TABLE IF NOT EXISTS aprs_position (
 id INTEGER PRIMARY KEY, callsign TEXT NOT NULL, lat REAL NOT NULL,
 lon REAL NOT NULL, received_utc TEXT NOT NULL, packet TEXT NOT NULL)""")
db.commit()
aprs_tab=ttk.Frame(tabs,padding=12)
tabs.add(aprs_tab,text="APRS")
ttk.Label(aprs_tab,text="Paste received TNC2 uncompressed ! or = position packet").pack(anchor="w")
aprs_input=ttk.Entry(aprs_tab)
aprs_input.pack(fill="x")
aprs_plot=tk.Canvas(aprs_tab,width=420,height=240)
aprs_plot.pack(fill="x")
aprs_list=ttk.Treeview(aprs_tab,columns=("Callsign","Latitude","Longitude","Received UTC"),show="headings")
for col in ("Callsign","Latitude","Longitude","Received UTC"):
    aprs_list.heading(col,text=col)
def aprs_refresh():
    aprs_list.delete(*aprs_list.get_children())
    rows=list(db.execute("SELECT callsign,lat,lon,received_utc FROM aprs_position ORDER BY id DESC LIMIT 100"))
    aprs_plot.delete("all")
    aprs_plot.create_text(15,12,text="N ↑",anchor="w")
    for row in rows:
        aprs_list.insert("","end",values=row)
    if not rows:
        return
    latest={row[0]:row for row in reversed(rows)}
    xs=[r[2] for r in latest.values()]
    ys=[r[1] for r in latest.values()]
    dx=max(.001,max(xs)-min(xs))
    dy=max(.001,max(ys)-min(ys))
    for call,lat,lon,_ in latest.values():
        x=20+330*(lon-min(xs))/dx
        y=210-180*(lat-min(ys))/dy
        aprs_plot.create_oval(x-4,y-4,x+4,y+4,fill="red")
        aprs_plot.create_text(x+6,y-7,text=call,anchor="w")
def aprs_save():
    from datetime import datetime, timezone
    packet=aprs_input.get().strip()
    m=re.fullmatch(r"([A-Z0-9]{1,6}(?:-[0-9]{1,2})?)>[^:\r\n]+:[!=](\d{2})(\d{2}\.\d{2})([NS])([/\\A-Z0-9])(\d{3})(\d{2}\.\d{2})([EW])([!-~])([^\r\n]*)",packet)
    if not m or len(packet)>512:
        messagebox.showerror("APRS","Unsupported packet format.")
        return
    lat=(int(m[2])+float(m[3])/60)*(-1 if m[4]=="S" else 1)
    lon=(int(m[6])+float(m[7])/60)*(-1 if m[8]=="W" else 1)
    if float(m[3])>=60 or float(m[7])>=60 or abs(lat)>90 or abs(lon)>180:
        messagebox.showerror("APRS","Invalid coordinates.")
        return
    with db:
        db.execute("INSERT INTO aprs_position(callsign,lat,lon,received_utc,packet) VALUES(?,?,?,?,?)",(m[1],lat,lon,datetime.now(timezone.utc).isoformat(),packet))
    aprs_refresh()
ttk.Button(aprs_tab,text="Decode & Save Position",command=aprs_save).pack(anchor="w")
ttk.Label(aprs_tab,text="Relative coordinate plot only; no geographic basemap or live receiver.").pack(anchor="w")
aprs_list.pack(fill="both",expand=True)
aprs_refresh()


# Phase 4F: equipment profiles, not active hardware drivers.
db.execute("CREATE TABLE IF NOT EXISTS equipment_selection (id INTEGER PRIMARY KEY CHECK(id=1), model TEXT NOT NULL)")
db.commit()
equipment_tab=ttk.Frame(tabs,padding=16)
tabs.add(equipment_tab,text="Radio Profiles")
equipment_profiles={
 "Baofeng UV-5G":"GMRS — Android USB read tools exist; desktop driver not implemented.",
 "Baofeng BF-5RH Pro":"Amateur — GPS/APRS protocol unverified.",
 "BTECH GMRS-50PRO":"GMRS — USB and telemetry protocol unverified.",
 "AnyTone AT-D578UV III Plus":"Amateur — analog/DMR protocol unverified."
}
saved_equipment=db.execute("SELECT model FROM equipment_selection WHERE id=1").fetchone()
equipment_model=tk.StringVar(value=saved_equipment[0] if saved_equipment and saved_equipment[0] in equipment_profiles else "Baofeng UV-5G")
equipment_detail=tk.StringVar()
ttk.Label(equipment_tab,text="Active equipment profile").pack(anchor="w")
ttk.Combobox(equipment_tab,textvariable=equipment_model,values=list(equipment_profiles),state="readonly").pack(fill="x")
def equipment_refresh(*_):
    equipment_detail.set(equipment_profiles[equipment_model.get()])
def equipment_save():
    with db:
        db.execute("INSERT OR REPLACE INTO equipment_selection VALUES(1,?)",(equipment_model.get(),))
    messagebox.showinfo("Equipment","Profile saved locally. No radio commands sent.")
equipment_model.trace_add("write",equipment_refresh)
ttk.Label(equipment_tab,textvariable=equipment_detail,wraplength=480).pack(anchor="w",pady=10)
ttk.Button(equipment_tab,text="Save Equipment Profile",command=equipment_save).pack(anchor="w")
ttk.Label(equipment_tab,text="Selection does not activate a hardware driver.").pack(anchor="w")
equipment_refresh()


# Phase 4G: offline weather reference and emergency message preparation.
weather_tab=ttk.Frame(tabs,padding=12)
tabs.add(weather_tab,text="Weather / Emergency")
ttk.Label(weather_tab,text="NOAA Weather Radio — receive only (MHz)").pack(anchor="w")
ttk.Label(weather_tab,text="162.400   162.425   162.450   162.475\n162.500   162.525   162.550").pack(anchor="w")
ttk.Label(weather_tab,text="No live weather feed or automatic alerts.").pack(anchor="w")
emergency_checks=[]
for item in ("Call 911 when available","Identify station and location","Describe emergency and assistance needed","Report injuries and hazards","Confirm receipt; follow responder instructions"):
    var=tk.BooleanVar()
    emergency_checks.append(var)
    ttk.Checkbutton(weather_tab,text=item,variable=var).pack(anchor="w")
emergency_entries=[]
for label in ("Station / name","Location / coordinates","Emergency and assistance needed"):
    ttk.Label(weather_tab,text=label).pack(anchor="w")
    entry=ttk.Entry(weather_tab)
    entry.pack(fill="x")
    emergency_entries.append(entry)
emergency_output=tk.Text(weather_tab,height=7,wrap="word",state="disabled")
def emergency_prepare():
    from datetime import datetime, timezone
    station,location,details=[e.get().strip() for e in emergency_entries]
    if not details:
        messagebox.showerror("Emergency message","Describe the emergency and assistance needed.")
        return
    msg=f"Emergency assistance requested\nStation: {station or 'Not specified'}\nLocation: {location or 'Not specified'}\nDetails: {details}\nPrepared UTC: {datetime.now(timezone.utc).isoformat()}"
    emergency_output.configure(state="normal")
    emergency_output.delete("1.0","end")
    emergency_output.insert("1.0",msg)
    emergency_output.configure(state="disabled")
ttk.Button(weather_tab,text="Prepare message",command=emergency_prepare).pack(anchor="w")
emergency_output.pack(fill="both",expand=True)
ttk.Label(weather_tab,text="Manual review only. Nothing sent. Not an emergency dispatch service.").pack(anchor="w")


import webbrowser
nws_links=ttk.Frame(weather_tab)
nws_links.pack(anchor="w")
for label,url in (("Live NWS Radar","https://radar.weather.gov/"),("Warnings & Alerts","https://www.weather.gov/"),("Forecast Maps","https://www.weather.gov/forecastmaps")):
    ttk.Button(nws_links,text=label,command=lambda u=url:webbrowser.open(u)).pack(side="left")
ttk.Label(weather_tab,text="NWS maps open in browser; internet required. Check observation timestamps.").pack(anchor="w")


# Phase 4H: independent antenna performance test log.
db.execute("""CREATE TABLE IF NOT EXISTS antenna_test (
 id INTEGER PRIMARY KEY, service TEXT, kind TEXT, antenna TEXT, configuration TEXT,
 frequency REAL, swr REAL, power REAL, distance REAL, bearing REAL,
 signal TEXT, notes TEXT, utc TEXT)""")
db.commit()
antenna_tab=ttk.Frame(tabs,padding=8)
tabs.add(antenna_tab,text="Antenna Tests")
antenna_service=tk.StringVar(value="GMRS")
antenna_kind=tk.StringVar(value="Bench / receive only")
ttk.Combobox(antenna_tab,textvariable=antenna_service,values=("GMRS","Amateur Radio"),state="readonly").grid(row=0,column=0,sticky="ew")
ttk.Combobox(antenna_tab,textvariable=antenna_kind,values=("Bench / receive only","Contact successful","Contact unsuccessful"),state="readonly").grid(row=0,column=1,sticky="ew")
antenna_fields=[]
for i,label in enumerate(("Antenna / project ID","Configuration / revision","Frequency MHz","SWR","Power W","Distance miles","True bearing degrees","Signal report","Notes")):
    row=1+i//2
    col=(i%2)*2
    ttk.Label(antenna_tab,text=label).grid(row=row,column=col,sticky="w")
    e=ttk.Entry(antenna_tab,width=22)
    e.grid(row=row,column=col+1,sticky="ew")
    antenna_fields.append(e)
antenna_filter=tk.StringVar()
antenna_summary=tk.StringVar()
ttk.Label(antenna_tab,text="Filter antenna").grid(row=7,column=0)
ttk.Entry(antenna_tab,textvariable=antenna_filter).grid(row=7,column=1)
ttk.Label(antenna_tab,textvariable=antenna_summary).grid(row=8,column=0,columnspan=4,sticky="w")
antenna_table=ttk.Treeview(antenna_tab,columns=("UTC","Antenna","Type","MHz","SWR","W","Miles","Bearing","Signal","Revision","Notes"),show="headings")
for col in antenna_table["columns"]:
    antenna_table.heading(col,text=col)
    antenna_table.column(col,width=95)
def antenna_refresh(*_):
    antenna_table.delete(*antenna_table.get_children())
    rows=[r for r in db.execute("SELECT utc,antenna,kind,frequency,swr,power,distance,bearing,signal,configuration,notes FROM antenna_test WHERE service=? ORDER BY id DESC",(antenna_service.get(),)) if antenna_filter.get().lower() in r[1].lower()]
    for r in rows:
        antenna_table.insert("","end",values=tuple("" if v is None else v for v in r))
    swrs=[r[4] for r in rows if r[4] is not None]
    antenna_summary.set(f"{len(rows)} tests; {sum(r[2]=='Contact successful' for r in rows)} successful contacts"+(f"; lowest SWR {min(swrs):.2f}" if swrs else ""))
def antenna_save():
    from datetime import datetime, timezone
    a,c,f,s,p,d,b,signal,notes=[e.get().strip() for e in antenna_fields]
    try:
        vals=[float(v) if v else None for v in (f,s,p,d,b)]
        if not a or vals[0] is None or vals[0]<=0 or any(v is not None and (not math.isfinite(v) or v<lo or (hi is not None and v>=hi)) for v,lo,hi in zip(vals,(0,1,0,0,0),(None,None,None,None,360))):
            raise ValueError("Check antenna ID and numeric ranges.")
        with db:
            db.execute("INSERT INTO antenna_test(service,kind,antenna,configuration,frequency,swr,power,distance,bearing,signal,notes,utc) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(antenna_service.get(),antenna_kind.get(),a,c,*vals,signal,notes,datetime.now(timezone.utc).isoformat()))
        antenna_refresh()
    except (ValueError,sqlite3.Error) as exc:
        messagebox.showerror("Antenna test",str(exc))
ttk.Button(antenna_tab,text="Save Test",command=antenna_save).grid(row=6,column=0)
antenna_table.grid(row=9,column=0,columnspan=4,sticky="nsew")
antenna_tab.rowconfigure(9,weight=1)
ttk.Label(antenna_tab,text="SWR alone does not establish antenna efficiency or gain.").grid(row=10,column=0,columnspan=4)
antenna_service.trace_add("write",antenna_refresh)
antenna_filter.trace_add("write",antenna_refresh)
antenna_refresh()


# Phase 4G-2: coordinate-based local NWS forecast.
local_weather=ttk.Frame(weather_tab)
local_weather.pack(anchor="w")
weather_coords=[]
for label in ("Latitude","Longitude"):
    ttk.Label(local_weather,text=label).pack(side="left")
    e=ttk.Entry(local_weather,width=12)
    e.pack(side="left")
    weather_coords.append(e)
def open_local_weather():
    try:
        lat,lon=[float(e.get()) for e in weather_coords]
        if not math.isfinite(lat) or not math.isfinite(lon) or abs(lat)>90 or abs(lon)>180:
            raise ValueError("Coordinates out of range.")
        webbrowser.open(f"https://forecast.weather.gov/MapClick.php?lat={lat}&lon={lon}")
    except ValueError as exc:
        messagebox.showerror("Local weather",str(exc))
ttk.Button(local_weather,text="Open local NWS forecast",command=open_local_weather).pack(side="left")
ttk.Label(weather_tab,text="Coordinates are sent to NWS when opening local weather.").pack(anchor="w")


# Phase 4G-3H: desktop map, with network requests isolated from Tk.
import urllib.request
import urllib.parse
import threading
import queue
import base64
from concurrent.futures import ThreadPoolExecutor
map_tab=ttk.Frame(tabs,padding=8)
tabs.add(map_tab,text="Field Map")
map_controls=ttk.Frame(map_tab)
map_controls.pack(fill="x")
MAP_CENTER_FILE = DATA / "map-center.json"
def valid_map_center(latitude, longitude):
    try:
        lat, lon = float(latitude), float(longitude)
        if math.isfinite(lat) and math.isfinite(lon) and -75 <= lat <= 75 and -180 <= lon <= 180:
            return lat, lon
    except (TypeError, ValueError, OverflowError):
        pass
    return None
def read_map_center():
    try:
        data = json.loads(MAP_CENTER_FILE.read_text(encoding="utf-8"))
        return valid_map_center(data.get("lat"), data.get("lon"))
    except (OSError, ValueError, AttributeError):
        return None
def save_map_center(lat, lon):
    try:
        MAP_CENTER_FILE.write_text(json.dumps({"lat":lat, "lon":lon}), encoding="utf-8")
    except OSError:
        pass
saved_map_center = read_map_center()
map_lat=tk.StringVar(value=str(saved_map_center[0]) if saved_map_center else "")
map_lon=tk.StringVar(value=str(saved_map_center[1]) if saved_map_center else "")
map_radius=tk.StringVar(value="5")
for label,var in (("Latitude",map_lat),("Longitude",map_lon)):
    ttk.Label(map_controls,text=label).pack(side="left")
    ttk.Entry(map_controls,textvariable=var,width=12).pack(side="left")
map_radius_combo=ttk.Combobox(map_controls,textvariable=map_radius,values=("0.25","0.5","1","2","5","10","25","50","100","250","500"),width=7,state="readonly")
map_radius_combo.pack(side="left")
# Prevent the combo box from accidentally jumping to another radius on mouse-wheel movement.
for event in ("<MouseWheel>","<Button-4>","<Button-5>"):
    map_radius_combo.bind(event,lambda _:"break")
ttk.Label(map_controls,text="mi radius").pack(side="left")
map_status=tk.StringVar(value="Choose My Location or enter coordinates. Online refresh shares the selected area with NOAA and Esri.")
map_center_status=tk.StringVar(value="Last saved map center (not current GPS)." if saved_map_center else "No map center selected.")
def map_center_edited(*_):
    map_center_status.set("Entered coordinates.")
map_lat.trace_add("write",map_center_edited)
map_lon.trace_add("write",map_center_edited)
def set_map_center(center, source):
    map_lat.set(str(center[0]))
    map_lon.set(str(center[1]))
    map_center_status.set(source)
map_canvas=tk.Canvas(map_tab,width=480,height=480,bg="#777777")
map_canvas.pack()
ttk.Label(map_tab,textvariable=map_status,wraplength=700).pack()
ttk.Label(map_tab,textvariable=map_center_status,wraplength=700).pack()
map_aprs=tk.BooleanVar(value=True)
map_radar=tk.BooleanVar(value=True)
map_warn=tk.BooleanVar(value=True)
map_layers=ttk.Frame(map_tab)
map_layers.pack()
map_images={}
map_queue=queue.Queue()
map_generation=0
map_extent=None
map_busy=False
map_pending_online=None
map_active_request=None
map_display_radius=None
map_zoom_after=None
map_wheel_remainder=0
map_wheel_last_time=-1.0
map_wheel_direction=0
def map_draw():
    map_canvas.delete("all")
    for key,enabled in (("base",True),("radar",map_radar.get()),("warnings",map_warn.get())):
        if enabled and key in map_images:
            map_canvas.create_image(0,0,anchor="nw",image=map_images[key])
    if map_extent is None:return
    x,y,d=map_extent
    map_canvas.create_oval(235,235,245,245,fill="#2463eb",outline="white")
    if map_aprs.get():
        seen=set()
        for call,lat,lon,stamp in db.execute("SELECT callsign,lat,lon,received_utc FROM aprs_position ORDER BY id DESC LIMIT 1000"):
            if call in seen or not (-85<lat<85 and -180<=lon<=180):continue
            seen.add(call)
            px=240+240*(6378137*math.radians(lon)-x)/d
            py=240-240*(6378137*math.log(math.tan(math.pi/4+math.radians(lat)/2))-y)/d
            if 0<=px<=480 and 0<=py<=480:
                map_canvas.create_oval(px-4,py-4,px+4,py+4,fill="#703bc2",outline="white")
                map_canvas.create_text(px,py+10,text=call,anchor="n",fill="white")
for label,var in (("Radar",map_radar),("Warnings",map_warn),("Saved APRS",map_aprs)):
    ttk.Checkbutton(map_layers,text=label,variable=var,command=map_draw).pack(side="left")
def map_extent_for(lat,lon,miles):
    x=6378137*math.radians(lon)
    y=6378137*math.log(math.tan(math.pi/4+math.radians(lat)/2))
    d=miles*1609.344/math.cos(math.radians(lat))
    return x,y,d
def map_cancel_zoom():
    global map_zoom_after
    if map_zoom_after is not None:
        root.after_cancel(map_zoom_after)
        map_zoom_after=None
def map_stop_playback():
    global desktop_play
    if desktop_play is not None:
        root.after_cancel(desktop_play)
        desktop_play=None
def map_load(online):
    global map_generation,map_extent,map_busy,map_pending_online,map_display_radius
    map_cancel_zoom()
    center=valid_map_center(map_lat.get(),map_lon.get())
    if center is None:
        map_status.set("Choose My Location or enter valid latitude and longitude before refreshing.")
        return
    lat,lon=center
    try:
        miles=float(map_radius.get())
        if not math.isfinite(miles) or not 0.25<=miles<=500:raise ValueError()
    except ValueError:
        map_status.set("Enter a radius from 0.25 to 500 miles.")
        return
    map_stop_playback()
    if map_simulation:map_sim_stop()
    save_map_center(lat,lon)
    x,y,d=map_extent_for(lat,lon,miles)
    request=(x,y,d,miles)
    if not online:
        map_pending_online=None
        map_generation+=1
        map_extent=(x,y,d)
        map_display_radius=miles
        map_images.clear()
        map_draw()
        map_scale_update()
        map_status.set("Offline saved APRS plot; no weather.")
        return
    if map_busy:
        if map_active_request==(map_generation,request):
            map_pending_online=None
            return
        map_pending_online=request
        map_status.set("Updating map; the latest view will load when the current request finishes.")
        return
    map_start_request(request)

MAP_LAYER_URLS=(
    ("base","https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/export"),
    ("radar","https://mapservices.weather.noaa.gov/eventdriven/rest/services/radar/radar_base_reflectivity/MapServer/export"),
    ("warnings","https://mapservices.weather.noaa.gov/eventdriven/rest/services/WWA/watch_warn_adv/MapServer/export"))
def fetch_map_png(url,bbox,fmt,transparent,timeout):
    params=dict(bbox=bbox,bboxSR=3857,imageSR=3857,size="480,480",format=fmt,transparent=transparent,f="image")
    req=urllib.request.Request(url+"?"+urllib.parse.urlencode(params),headers={"User-Agent":"8N-HamLog/0.4","Accept":"image/png"})
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            data=response.read(4000001)
        if len(data)>4000000 or len(data)<33 or not data.startswith(b"\x89PNG\r\n\x1a\n") or data[12:16]!=b"IHDR":
            return None,"invalid PNG response"
        if struct.unpack(">II",data[16:24])!=(480,480):
            return None,"unexpected map image dimensions"
        return data,""
    except Exception as exc:
        code=getattr(exc,"code",None)
        return None,("HTTP "+str(code) if code else type(exc).__name__)
def map_fetch_layer(item,bbox):
    key,url=item
    if key=="base":
        # Opaque RGB street image first; alternate encoding/host and topographic fallback.
        attempts=(
            (url,"png24","Esri Street"),
            ("https://services.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/export","png8","Esri Street"),
            ("https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/export","png24","Esri Topographic fallback"))
        failures=[]
        for endpoint,fmt,source in attempts:
            data,error=fetch_map_png(endpoint,bbox,fmt,"false",8)
            if data:return key,(data,source,"")
            failures.append(error)
        return key,(None,"","; ".join(failures))
    data,error=fetch_map_png(url,bbox,"png32","true",12)
    return key,(data,key,error)
def map_start_request(request):
    global map_generation,map_busy,map_active_request,map_pending_online
    map_pending_online=None
    map_generation+=1
    generation=map_generation
    map_busy=True
    map_active_request=(generation,request)
    x,y,d,miles=request
    map_status.set("Loading new map; previous map remains visible." if "base" in map_images else "Loading map layers...")
    bbox=",".join(str(v) for v in (x-d,y-d,x+d,y+d))
    def worker():
        try:
            with ThreadPoolExecutor(max_workers=3) as pool:
                results=dict(pool.map(lambda item:map_fetch_layer(item,bbox),MAP_LAYER_URLS))
        except Exception:
            results={}
        map_queue.put((generation,request,results))
    threading.Thread(target=worker,daemon=True).start()
def map_poll():
    global map_busy,map_pending_online,map_active_request,map_extent,map_display_radius
    while True:
        try:g,request,results=map_queue.get_nowait()
        except queue.Empty:break
        map_busy=False
        map_active_request=None
        pending=map_pending_online
        map_pending_online=None
        if pending is not None:
            map_start_request(pending)
            continue
        if g!=map_generation:continue
        new_images={}
        base_source=""
        base_error="no image response"
        for key,result in results.items():
            data,source,error=result
            if key=="base":
                base_source=source
                base_error=error or "PNG decode failed"
            if not data:continue
            try:
                image=tk.PhotoImage(data=base64.b64encode(data).decode("ascii"))
                if image.width()==480 and image.height()==480:new_images[key]=image
            except tk.TclError:pass
        if "base" not in new_images:
            if "base" in map_images:
                # A failed zoom must not keep multiplying the scale of an unseen map.
                x,y,d,miles=request
                same_center=(map_extent is not None and abs(map_extent[0]-x)<1 and abs(map_extent[1]-y)<1)
                try: unchanged=abs(float(map_radius.get())-miles)<1e-8
                except ValueError: unchanged=False
                if same_center and unchanged and map_zoom_after is None and map_display_radius is not None:
                    map_radius.set(f"{map_display_radius:g}")
                    map_status.set("Close-up map unavailable ("+base_error+"). Restored the last visible zoom; try again.")
                else:
                    map_status.set("Basemap unavailable ("+base_error+"). Previous map still displayed; try Refresh online.")
            else:
                x,y,d,miles=request
                map_extent=(x,y,d)
                map_display_radius=miles
                map_images.clear()
                map_draw()
                map_status.set("Basemap unavailable ("+base_error+"). Showing offline saved markers only; try Refresh online.")
            map_scale_update()
            continue
        x,y,d,miles=request
        map_extent=(x,y,d)
        map_display_radius=miles
        map_images.clear()
        map_images.update(new_images)
        if "radar" in map_images:desktop_capture()
        map_draw()
        map_scale_update()
        map_status.set("Loaded "+datetime.now(timezone.utc).strftime("%H:%M:%S UTC")+"; "+base_source+"; layers: "+", ".join(map_images)+". Check official NWS alerts for current conditions.")
    root.after(200,map_poll)
ttk.Button(map_controls,text="Refresh online",command=lambda:map_load(True)).pack(side="left")
ttk.Button(map_layers,text="Offline plot",command=lambda:map_load(False)).pack(side="left")
ttk.Label(map_tab,text="Basemap: Esri and contributors. Weather: NOAA/NWS. APRS: saved imports, not live tracking.").pack()
root.after(200,map_poll)


# Desktop map parity: link coordinates to existing database records.
for table in ("repeater","antenna_test"):
    columns={row[1] for row in db.execute("PRAGMA table_info("+table+")")}
    for column in ("lat","lon"):
        if column not in columns:
            db.execute("ALTER TABLE "+table+" ADD COLUMN "+column+" REAL")
db.commit()
map_gmrs=tk.BooleanVar(value=True)
map_ham=tk.BooleanVar(value=True)
map_tests=tk.BooleanVar(value=True)
original_map_draw=map_draw
def map_draw():
    original_map_draw()
    if map_extent is None:return
    x,y,d=map_extent
    for table in ("repeater","antenna_test"):
        query=("SELECT service,name,output_mhz,lat,lon FROM repeater" if table=="repeater" else "SELECT service,antenna,frequency,lat,lon FROM antenna_test")
        for service,name,freq,lat,lon in db.execute(query):
            if lat is None or lon is None or not (-85<lat<85 and -180<=lon<=180):continue
            if table=="repeater" and not (map_gmrs.get() if service=="GMRS" else map_ham.get()):continue
            if table=="antenna_test" and not map_tests.get():continue
            px=240+240*(6378137*math.radians(lon)-x)/d
            py=240-240*(6378137*math.log(math.tan(math.pi/4+math.radians(lat)/2))-y)/d
            if not (0<=px<=480 and 0<=py<=480):continue
            color="#087342" if service=="GMRS" else "#a14b00"
            if table=="repeater":map_canvas.create_polygon(px,py-6,px-6,py+6,px+6,py+6,fill=color,outline="white")
            else:map_canvas.create_rectangle(px-5,py-5,px+5,py+5,fill="#92400e",outline="white")
            map_canvas.create_text(px,py+9,text=str(name)+" "+str(freq)+" MHz",anchor="n",fill="white")
for label,var in (("GMRS",map_gmrs),("Amateur",map_ham),("Antenna tests",map_tests)):
    ttk.Checkbutton(map_layers,text=label,variable=var,command=map_draw).pack(side="left")
def map_assign_location():
    dialog=tk.Toplevel(root)
    dialog.title("Assign saved record location")
    kind=tk.StringVar(value="repeater")
    ttk.Combobox(dialog,textvariable=kind,values=("repeater","antenna_test"),state="readonly").pack()
    records=ttk.Combobox(dialog,state="readonly",width=65)
    records.pack()
    ids=[]
    def reload(*_):
        ids.clear()
        rows=list(db.execute("SELECT id,name,output_mhz FROM repeater" if kind.get()=="repeater" else "SELECT id,antenna,frequency FROM antenna_test ORDER BY id DESC"))
        ids.extend(r[0] for r in rows)
        records["values"]=[f"{r[0]}: {r[1]} / {r[2]} MHz" for r in rows]
        records.set("")
    kind.trace_add("write",reload)
    reload()
    entries=[]
    for label,value in (("Latitude",map_lat.get()),("Longitude",map_lon.get())):
        ttk.Label(dialog,text=label).pack()
        e=ttk.Entry(dialog)
        e.insert(0,value)
        e.pack()
        entries.append(e)
    def save():
        try:
            i=records.current()
            lat,lon=[float(e.get()) for e in entries]
            if i<0 or not (-90<=lat<=90 and -180<=lon<=180):raise ValueError("Select a record and valid coordinates.")
            table=kind.get()
            if table not in ("repeater","antenna_test"):raise ValueError("Invalid record type")
            with db:db.execute("UPDATE "+table+" SET lat=?,lon=? WHERE id=?",(lat,lon,ids[i]))
            map_draw()
            dialog.destroy()
        except (ValueError,sqlite3.Error) as exc:messagebox.showerror("Map location",str(exc),parent=dialog)
    ttk.Button(dialog,text="Save location",command=save).pack()
ttk.Button(map_layers,text="Assign location",command=map_assign_location).pack(side="left")
# Session-only radar playback. Images are retained in memory, not refetched.
desktop_frames=[]
desktop_frame_key=None
desktop_play=None
desktop_collect=None
desktop_index=0
desktop_play_status=tk.StringVar(value="No session snapshots.")
def desktop_capture():
    global desktop_frame_key,desktop_index
    if map_extent!=desktop_frame_key:
        desktop_frames.clear()
        desktop_frame_key=map_extent
    desktop_frames.append((map_images["radar"],datetime.now(timezone.utc).isoformat()))
    del desktop_frames[:-12]
    desktop_index=len(desktop_frames)-1
    desktop_play_status.set(f"{len(desktop_frames)} snapshots; retrieval time only.")
def desktop_show(i):
    global desktop_index
    if not desktop_frames or desktop_frame_key!=map_extent:return
    desktop_index=i%len(desktop_frames)
    image,stamp=desktop_frames[desktop_index]
    map_images["radar"]=image
    map_draw()
    desktop_play_status.set(f"Frame {desktop_index+1}/{len(desktop_frames)} retrieved {stamp}; other layers not historical.")
def desktop_tick():
    global desktop_play
    if map_busy or tabs.select()!=str(map_tab) or len(desktop_frames)<2 or desktop_frame_key!=map_extent:
        desktop_play=None
        return
    desktop_show(desktop_index+1)
    desktop_play=root.after(800,desktop_tick)
def desktop_toggle():
    global desktop_play
    if desktop_play is not None:
        root.after_cancel(desktop_play)
        desktop_play=None
    elif len(desktop_frames)>1 and desktop_frame_key==map_extent:desktop_tick()
def desktop_collect_tick():
    global desktop_collect
    if tabs.select()==str(map_tab):map_load(True)
    desktop_collect=root.after(300000,desktop_collect_tick)
def desktop_collect_toggle():
    global desktop_collect
    if desktop_collect is not None:
        root.after_cancel(desktop_collect)
        desktop_collect=None
        collect_button.configure(text="Collect every 5 min")
    else:
        collect_button.configure(text="Stop collection")
        desktop_collect_tick()
play_controls=ttk.Frame(map_tab)
play_controls.pack()
collect_button=ttk.Button(play_controls,text="Collect every 5 min",command=desktop_collect_toggle)
collect_button.pack(side="left")
for label,command in (("Previous",lambda:desktop_show(desktop_index-1)),("Play / pause",desktop_toggle),("Next",lambda:desktop_show(desktop_index+1))):
    ttk.Button(play_controls,text=label,command=command).pack(side="left")
ttk.Label(map_tab,textvariable=desktop_play_status,wraplength=700).pack()

# Desktop map interaction parity
map_drag=None
def map_drag_start(event):
    global map_drag
    map_drag=None
    if map_extent is not None and not map_busy and map_zoom_after is None and not map_simulation:
        map_drag=(event.x,event.y,map_extent)
def map_drag_move(event):
    global map_drag
    if map_drag is None:return
    px,py,extent=map_drag
    map_canvas.move("all",event.x-px,event.y-py)
    map_drag=(event.x,event.y,extent)
def map_drag_begin(event):
    map_canvas.focus_set()
    map_drag_start(event)
    map_canvas._drag_origin=(event.x,event.y)
def map_drag_end(event):
    global map_drag
    if map_drag is None:return
    x,y,d=map_drag[2]
    px,py=map_canvas._drag_origin
    map_drag=None
    dx,dy=event.x-px,event.y-py
    if abs(dx)+abs(dy)<5:
        if dx or dy:map_draw()
        return
    # Keep the last correctly georeferenced map visible while fetching a new center.
    map_draw()
    x-=2*d*dx/480
    y+=2*d*dy/480
    map_lat.set(str(max(-75,min(75,math.degrees(2*math.atan(math.exp(y/6378137))-math.pi/2)))))
    map_lon.set(str((math.degrees(x/6378137)+180)%360-180))
    map_load(True)
def map_apply_zoom():
    global map_zoom_after
    map_zoom_after=None
    map_load(True)
def map_schedule_zoom():
    global map_zoom_after
    map_cancel_zoom()
    map_status.set("Zoom selected. Loading the new view shortly...")
    map_zoom_after=root.after(500,map_apply_zoom)
def map_zoom_step(factor):
    if valid_map_center(map_lat.get(),map_lon.get()) is None:
        map_status.set("Choose My Location or enter coordinates before zooming.")
        return
    try:
        old=float(map_radius.get())
        if not math.isfinite(old):return
        new=round(max(.25,min(500,old*factor)),2)
        if old==new:return
        map_radius.set(f"{new:g}")
    except ValueError:return
    map_schedule_zoom()
def map_reset_zoom():
    global map_wheel_remainder,map_wheel_last_time,map_wheel_direction
    map_wheel_remainder=0
    map_wheel_last_time=-1.0
    map_wheel_direction=0
    map_radius.set("5")
    if valid_map_center(map_lat.get(),map_lon.get()) is None:
        map_status.set("10-mile view reset. Choose a map location.")
        return
    map_load(True)
def map_mouse_wheel(event):
    # A precision wheel can emit many tiny deltas or a single large burst.
    # Use one gentle zoom step per notch, throttled to avoid jumping.
    global map_wheel_remainder,map_wheel_last_time,map_wheel_direction
    number=getattr(event,"num",None)
    delta=getattr(event,"delta",0)
    if number in (4,5):
        direction=1 if number==4 else -1
        map_wheel_remainder=0
    elif delta:
        if sys.platform=="win32":
            if map_wheel_remainder*delta<0:map_wheel_remainder=0
            map_wheel_remainder+=delta
            steps=int(map_wheel_remainder/120)
            if not steps:return "break"
            map_wheel_remainder-=steps*120
            direction=1 if steps>0 else -1
        else:direction=1 if delta>0 else -1
    else:return "break"
    now=time.monotonic()
    if direction==map_wheel_direction and now-map_wheel_last_time<.09:
        return "break"
    map_wheel_last_time=now
    map_wheel_direction=direction
    map_zoom_step(.90 if direction>0 else 1/.90)
    return "break"

# Request Windows device location only when the operator clicks My Location.
# The provider may return no fix; never invent a position.
WINDOWS_LOCATION_SCRIPT = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Device
$watcher = New-Object System.Device.Location.GeoCoordinateWatcher
try {
  [void]$watcher.TryStart($false, [TimeSpan]::FromSeconds(8))
  $p = $watcher.Position.Location
  if ($null -ne $p -and -not $p.IsUnknown) {
    [pscustomobject]@{lat=[double]$p.Latitude; lon=[double]$p.Longitude} | ConvertTo-Json -Compress
  }
} finally {
  $watcher.Stop()
  $watcher.Dispose()
}
"""
def windows_map_location():
    if sys.platform != "win32":
        return None
    executable=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    if not executable.is_file():
        found=shutil.which("powershell.exe")
        if not found:return None
        executable=Path(found)
    try:
        result=subprocess.run([str(executable),"-NoProfile","-NonInteractive","-Command",WINDOWS_LOCATION_SCRIPT],
            capture_output=True,text=True,timeout=15,check=False,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if result.returncode!=0:return None
        obj=json.loads(result.stdout)
        return valid_map_center(obj.get("lat"),obj.get("lon"))
    except (OSError,subprocess.TimeoutExpired,ValueError,AttributeError):
        return None
map_location_queue=queue.Queue()
map_location_busy=False
def map_location_worker():
    # Worker never accesses any Tk controls.
    try: result=windows_map_location()
    except Exception: result=None
    map_location_queue.put(result)
def map_location_fallback():
    center=valid_map_center(map_lat.get(),map_lon.get())
    if center is None:
        center=valid_map_center(*[e.get() for e in weather_coords])
    if center is not None:
        set_map_center(center,"Windows location unavailable; using entered/saved coordinates.")
        map_load(False)
        map_status.set("Saved or entered center shown offline. Verify it, then click Refresh online.")
    else:
        map_status.set("Windows location unavailable. Enter latitude and longitude, then refresh online.")
        map_center_status.set("No current location fix. Check Windows Settings > Privacy & security > Location, or enter coordinates manually.")
def map_windows_center():
    global map_location_busy
    if map_location_busy:return
    map_radius.set("5")
    if sys.platform!="win32":
        map_location_fallback()
        return
    map_location_busy=True
    map_status.set("Finding this PC's location (up to 15 seconds)...")
    map_location_button.configure(state="disabled")
    initial_fields=(map_lat.get(),map_lon.get())
    threading.Thread(target=map_location_worker,daemon=True).start()
    def poll():
        global map_location_busy
        try:center=map_location_queue.get_nowait()
        except queue.Empty:
            root.after(150,poll)
            return
        map_location_busy=False
        map_location_button.configure(state="normal")
        if initial_fields!=(map_lat.get(),map_lon.get()):
            map_status.set("Coordinates edited while locating; use Refresh online.")
            return
        if center is None:
            map_location_fallback()
            return
        set_map_center(center,"Windows device location (estimated by the PC).")
        if tabs.select()==str(map_tab):map_load(True)
        else:save_map_center(*center)
    root.after(150,poll)
# User-initiated location search. Open-Meteo/GeoNames city and postal-code data.
# The free endpoint is for this private, non-commercial prototype.
LOCATION_SEARCH_URL = "https://geocoding-api.open-meteo.com/v1/search"
def parse_location_results(payload):
    if not isinstance(payload,dict) or payload.get("error"):
        raise ValueError("Location search provider returned an error.")
    rows=[]
    seen=set()
    for row in payload.get("results",[]):
        if not isinstance(row,dict):continue
        center=valid_map_center(row.get("latitude"),row.get("longitude"))
        if center is None:continue
        pieces=[]
        for key in ("name","admin2","admin1","country"):
            text=str(row.get(key) or "").strip()
            if text and text not in pieces:pieces.append(text)
        if not pieces:continue
        label=", ".join(pieces)
        dedup=(label.casefold(),round(center[0],5),round(center[1],5))
        if dedup in seen:continue
        seen.add(dedup)
        rows.append((label,center[0],center[1]))
    return rows[:15]
def search_map_locations(query, us_only=True):
    query=query.strip()
    if not 2<=len(query)<=120:raise ValueError("Enter a town, city, or ZIP code (2–120 characters).")
    params={"name":query,"count":15,"language":"en","format":"json"}
    if us_only:params["countryCode"]="US"
    req=urllib.request.Request(LOCATION_SEARCH_URL+"?"+urllib.parse.urlencode(params),
        headers={"User-Agent":"8N-HamLog/0.4 (personal location search)","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=10) as response:
        raw=response.read(500001)
    if len(raw)>500000:raise ValueError("Location result is too large.")
    return parse_location_results(json.loads(raw.decode("utf-8")))
def map_local_center():
    dialog=tk.Toplevel(root)
    dialog.title("Choose Field Map Location")
    dialog.transient(root)
    dialog.grab_set()
    dialog.configure(background="#252a32")
    panel=ttk.Frame(dialog,padding=16)
    panel.pack(fill="both",expand=True)
    ttk.Label(panel,text="Choose a map center",font=("Arial",18,"bold")).pack(anchor="w")
    ttk.Label(panel,text="Search a city, state, or ZIP code (for example, Blanchard, OK).",wraplength=580).pack(anchor="w",pady=(4,8))
    row=ttk.Frame(panel);row.pack(fill="x")
    search_text=tk.StringVar()
    search_entry=ttk.Entry(row,textvariable=search_text,width=43)
    search_entry.pack(side="left",fill="x",expand=True,padx=(0,6))
    us_only=tk.BooleanVar(value=True)
    ttk.Checkbutton(panel,text="United States only",variable=us_only).pack(anchor="w")
    status=tk.StringVar(value="Type a place and press Search; results are town/postal centers, not GPS fixes.")
    ttk.Label(panel,textvariable=status,wraplength=580).pack(anchor="w",pady=(6,4))
    results_frame=ttk.Frame(panel);results_frame.pack(fill="both",expand=True)
    results_box=tk.Listbox(results_frame,width=72,height=7,bg="#353c46",fg="#eeeeee",
        selectbackground=GOLD,selectforeground=GOLD_TEXT,exportselection=False,selectmode=tk.BROWSE)
    scrollbar=ttk.Scrollbar(results_frame,orient="vertical",command=results_box.yview)
    results_box.configure(yscrollcommand=scrollbar.set)
    results_box.pack(side="left",fill="both",expand=True);scrollbar.pack(side="right",fill="y")
    found=[]
    result_queue=queue.Queue()
    search_busy=False
    closed=False
    def finish():
        nonlocal closed
        closed=True
        dialog.destroy()
    dialog.protocol("WM_DELETE_WINDOW",finish)
    def select_center(center,source):
        finish()
        map_radius.set("5")
        set_map_center(center,source)
        map_load(True)
    def result_index():
        selected=results_box.curselection()
        if len(found)==1:
            return 0
        if selected and 0<=selected[0]<len(found):
            return selected[0]
        return None
    def use_result(event=None):
        index=result_index()
        if index is None:
            status.set("Click the correct row first.")
            return
        name,lat,lon=found[index]
        select_center((lat,lon),"Selected place: "+name+" (town/postal center).")
    use=ttk.Button(panel,text="Use selected location",command=use_result,state="disabled")
    use.pack(anchor="w",pady=5)
    def result_selection_changed(event=None):
        index=result_index()
        use.configure(state="normal" if index is not None else "disabled")
        if index is not None:
            status.set("Selected: "+found[index][0]+". Click Use selected location.")
    results_box.bind("<<ListboxSelect>>",result_selection_changed)
    results_box.bind("<Double-Button-1>",use_result)
    results_box.bind("<Return>",use_result)
    ttk.Separator(panel).pack(fill="x",pady=8)
    ttk.Label(panel,text="Or enter coordinates directly:").pack(anchor="w")
    coordrow=ttk.Frame(panel);coordrow.pack(fill="x")
    latvar=tk.StringVar(value=map_lat.get());lonvar=tk.StringVar(value=map_lon.get())
    for label,var in (("Latitude",latvar),("Longitude",lonvar)):
        ttk.Label(coordrow,text=label).pack(side="left")
        ttk.Entry(coordrow,textvariable=var,width=14).pack(side="left",padx=4)
    def manual():
        center=valid_map_center(latvar.get(),lonvar.get())
        if center is None:
            status.set("Enter valid coordinates: latitude -75 to 75 and longitude -180 to 180.")
            return
        select_center(center,"Manually entered coordinates.")
    ttk.Button(coordrow,text="Use coordinates",command=manual).pack(side="left",padx=4)
    bottom=ttk.Frame(panel);bottom.pack(fill="x",pady=(10,2))
    def device():
        finish()
        map_windows_center()
    ttk.Button(bottom,text="Use Windows location",command=device).pack(side="left")
    saved=read_map_center()
    ttk.Button(bottom,text="Use last saved center",state="normal" if saved else "disabled",
        command=lambda:select_center(saved,"Last saved map center (not current GPS).") if saved else None).pack(side="left",padx=5)
    ttk.Button(bottom,text="Cancel",command=finish).pack(side="right")
    ttk.Label(panel,text="Search sends only your typed city or ZIP to Open-Meteo (GeoNames, CC BY 4.0; personal prototype). Selecting a center refreshes Esri and NOAA map layers.",wraplength=580,justify="left").pack(anchor="w",pady=(8,0))
    def poll():
        nonlocal search_busy
        if closed:return
        try:rows,error=result_queue.get_nowait()
        except queue.Empty:
            dialog.after(120,poll)
            return
        search_busy=False
        search_button.configure(state="normal")
        found.clear();results_box.delete(0,"end")
        if error:
            status.set("Search unavailable. Try again or enter coordinates manually.")
            return
        found.extend(rows)
        for name,lat,lon in found:
            results_box.insert("end",f"{name}   ({lat:.4f}, {lon:.4f})")
        if len(found)==1:
            results_box.selection_set(0)
            results_box.activate(0)
            results_box.see(0)
            result_selection_changed()
            use.focus_set()
        elif found:
            use.configure(state="disabled")
            status.set(f"{len(found)} results. Click the correct row; then choose Use selected location.")
        else:
            use.configure(state="disabled")
            status.set("No matches. Try the city and state or a nearby ZIP code.")
    def start_search(event=None):
        nonlocal search_busy
        q=search_text.get().strip()
        if search_busy:return
        if not 2<=len(q)<=120:
            status.set("Enter a city, state, or ZIP code.")
            return
        search_busy=True
        found.clear();results_box.delete(0,"end")
        use.configure(state="disabled")
        search_button.configure(state="disabled")
        status.set("Searching for places...")
        scope=us_only.get()
        def worker():
            try:result_queue.put((search_map_locations(q,scope),None))
            except Exception:result_queue.put(([],True))
        threading.Thread(target=worker,daemon=True).start()
        dialog.after(120,poll)
    search_button=ttk.Button(row,text="Search",command=start_search)
    search_button.pack(side="left")
    search_entry.bind("<Return>",start_search)
    search_entry.focus_set()
map_canvas.bind("<ButtonPress-1>",map_drag_begin)
map_canvas.bind("<B1-Motion>",map_drag_move)
map_canvas.bind("<ButtonRelease-1>",map_drag_end)
map_canvas.bind("<MouseWheel>",map_mouse_wheel)
map_canvas.bind("<Button-4>",map_mouse_wheel)
map_canvas.bind("<Button-5>",map_mouse_wheel)
map_radius_combo.bind("<<ComboboxSelected>>",lambda e:map_schedule_zoom() if valid_map_center(map_lat.get(),map_lon.get()) else None)
ttk.Button(map_controls,text="Reset 10 mi",command=map_reset_zoom).pack(side="left",padx=4)
map_location_button=ttk.Button(map_layers,text="My Location / Choose",command=map_local_center)
map_location_button.pack(side="left")
ttk.Button(map_layers,text="+",command=lambda:map_zoom_step(.8)).pack(side="left")
ttk.Button(map_layers,text="−",command=lambda:map_zoom_step(1.25)).pack(side="left")
map_scale=tk.StringVar()
def map_scale_update(*_):
    try:
        radius=float(map_radius.get())
        text=f"{2*radius:g} mi across"
        if map_display_radius is not None and abs(map_display_radius-radius)>1e-8:
            text+=f" (showing {2*map_display_radius:g} mi until loaded)"
        map_scale.set(text+" · Mouse wheel or +/-")
    except ValueError:map_scale.set("Enter valid radius")
map_radius.trace_add("write",map_scale_update)
map_scale_update()
ttk.Label(map_controls,textvariable=map_scale).pack(side="left",padx=6)
def show_saved_map_center(event=None):
    if tabs.select()!=str(map_tab):
        map_stop_playback()
        if map_simulation:map_sim_stop()
        return
    if map_extent is None and valid_map_center(map_lat.get(),map_lon.get()):
        map_load(False)
        map_status.set("Last or entered map center loaded offline. Use Refresh online for map layers.")
tabs.bind("<<NotebookTabChanged>>",show_saved_map_center,add="+")
# Synthetic radar demonstration, never operational weather.
map_simulation=False
map_sim_tick=0
map_sim_after=None
map_sim_layers=None
def map_sim_draw():
    global map_sim_tick,map_sim_after
    map_canvas.delete("simulation")
    if not map_simulation:
        map_sim_after=None
        return
    for i in range(7):
        x=(i*67+map_sim_tick*3)%600-60
        y=75+i*48+22*math.sin(map_sim_tick/15+i)
        for radius,color in ((48,"#279943"),(31,"#e5bb16"),(15,"#c92d27")):
            map_canvas.create_oval(x-radius,y-radius,x+radius,y+radius,fill=color,outline="",stipple="gray50",tags="simulation")
    map_canvas.create_rectangle(0,0,480,25,fill="#a00000",tags="simulation")
    map_canvas.create_text(240,12,text="SIMULATION — NOT LIVE WEATHER",fill="white",tags="simulation")
    map_sim_tick+=1
    map_sim_after=root.after(150,map_sim_draw)
def map_sim_stop():
    global map_simulation,map_sim_after,map_sim_layers
    map_simulation=False
    if map_sim_after is not None:
        root.after_cancel(map_sim_after)
        map_sim_after=None
    map_canvas.delete("simulation")
    map_sim_button.configure(text="Start radar simulation")
    if map_sim_layers is not None:
        map_radar.set(map_sim_layers[0])
        map_warn.set(map_sim_layers[1])
        map_sim_layers=None
    map_draw()
def map_sim_toggle():
    global map_simulation,map_sim_layers
    if map_simulation:
        map_sim_stop()
        return
    if map_busy:
        map_status.set("Wait for the real map request to finish before starting simulation.")
        return
    map_stop_playback()
    map_sim_layers=(map_radar.get(),map_warn.get())
    map_simulation=True
    map_radar.set(False);map_warn.set(False);map_draw()
    map_sim_button.configure(text="Stop radar simulation")
    map_sim_draw()
map_sim_button=ttk.Button(map_tab,text="Start radar simulation",command=map_sim_toggle)
map_sim_button.pack()
root.mainloop()
