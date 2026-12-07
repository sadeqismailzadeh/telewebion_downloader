"""
Telewebion -> IDM list builder
Paste the archive-page link and ONE download link; the app collects every episode
and adds them to IDM's queue (or writes a .ps1 file) with names like "12 - <title>.mp4".
Numbering: oldest episode = 1.  Titles that repeat get (1), (2), ... (oldest = 1).
"""
import os, re, sys, time, queue, threading, subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse, parse_qs

APP_DIR = Path(__file__).resolve().parent
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
IDM_PATHS = [
    r"C:\Program Files (x86)\Internet Download Manager\IDMan.exe",
    r"C:\Program Files\Internet Download Manager\IDMan.exe",
]

# ---------------------------------------------------------------- pure logic
def parse_download_link(link):
    u = urlparse(link.strip())
    host = (u.netloc or "").lower()
    parts = [p for p in u.path.split("/") if p]
    if not host.startswith("dl.") or len(parts) < 3 or not parts[1].lower().startswith("0x"):
        raise ValueError(
            "That doesn't look like a Telewebion download link.\n"
            "It should start with https://dl.telewebion... and contain /<code>/0x.../<quality>/")
    q = parse_qs(u.query)
    return {"domain": host[3:], "uuid": parts[0], "quality": parts[2],
            "up": (q.get("up") or ["home"])[0]}

def build_url(cfg, ep_id):
    d, qu = cfg["domain"], cfg["quality"]
    return (f"https://dl.{d}/{cfg['uuid']}/{ep_id}/{qu}/"
            f"?coid={ep_id}&ql={qu}&dl={d}%2Fepisode%2F{ep_id}&up={cfg['up']}")

def safe(name, limit=100):
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "", name)
    name = " ".join(name.split()).strip(" .")
    return name[:limit].strip(" .")

def card_title(raw):
    for line in raw.translate(DIGITS).splitlines():
        line = " ".join(line.split())
        if not line or re.fullmatch(r"\d+:\d+(:\d+)?", line) or "بازدید" in line:
            continue
        return line
    return ""

def make_items(found, cfg, newest_first=True):
    """found: {episode_id: raw card text} in page order."""
    eps = [(i, card_title(raw)) for i, raw in found.items()]
    if newest_first:
        eps.reverse()
    titles = [safe(t) or "untitled" for _, t in eps]
    totals, seen, items = Counter(titles), Counter(), []
    for n, ((ep_id, _), t) in enumerate(zip(eps, titles), 1):
        if totals[t] > 1:
            seen[t] += 1
            t = f"{t} ({seen[t]})"
        items.append({"id": ep_id, "name": f"{n} - {t}.mp4", "url": build_url(cfg, ep_id)})
    return items

def ps(s):
    return "'" + s.replace("'", "''") + "'"

def build_ps1(items, save_dir):
    lines = [
        "# Adds all episodes to the IDM queue with proper names (does NOT start them).",
        r"$idm = 'C:\Program Files (x86)\Internet Download Manager\IDMan.exe'",
        r"if (-not (Test-Path $idm)) { $idm = 'C:\Program Files\Internet Download Manager\IDMan.exe' }",
        r"if (-not (Test-Path $idm)) { Write-Host 'IDMan.exe not found - edit the path at the top of this file'; pause; exit }",
        f"$dir = {ps(save_dir)}",
        r"New-Item -ItemType Directory -Force -Path $dir | Out-Null",
        "$items = @(",
        ",\n".join(f"  @({ps(i['url'])}, {ps(i['name'])})" for i in items),
        ")",
        "foreach ($it in $items) {",
        "  & $idm /n /a /d $it[0] /p $dir /f $it[1]",
        "  Start-Sleep -Milliseconds 400",
        "}",
        "Write-Host ('Added ' + $items.Count + ' downloads to the IDM queue. Start them from IDM when ready.')",
    ]
    return "\n".join(lines) + "\n"

def find_idm():
    return next((p for p in IDM_PATHS if os.path.exists(p)), None)

def add_to_idm(items, save_dir, idm, log):
    os.makedirs(save_dir, exist_ok=True)
    for k, it in enumerate(items, 1):
        subprocess.run([idm, "/n", "/a", "/d", it["url"], "/p", save_dir, "/f", it["name"]], check=False)
        time.sleep(0.4)
        if k % 10 == 0 or k == len(items):
            log(f"Added {k} of {len(items)} to IDM...")

# ---------------------------------------------------------------- browser part
SCAN_JS = r"""
() => {
  const sel = 'a[href*="/episode/0x"]';
  const idOf = a => (a.href.match(/episode\/(0x[0-9a-f]+)/i) || [])[1];
  const out = [];
  document.querySelectorAll(sel).forEach(a => {
    const id = idOf(a); if (!id) return;
    let el = a, best = '';
    for (let i = 0; i < 6 && el; i++, el = el.parentElement) {
      const ids = new Set([...el.querySelectorAll(sel)].map(idOf));
      if (ids.size > 1) break;
      best = el.innerText || best;
    }
    out.push([id, best]);
  });
  return out;
}
"""

def merge(found, scanned):
    for ep_id, raw in scanned:
        if ep_id not in found or len(raw) > len(found[ep_id]):
            found[ep_id] = raw

def collect_episodes(archive_url, show_browser, log):
    """Returns (found, program_name). found keeps page order (top to bottom)."""
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    except ImportError:
        raise RuntimeError("The browser component isn't installed yet. Run setup.bat first.")
    found = {}
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=not show_browser)
        except Exception as e:
            raise RuntimeError("Could not start the browser. Run setup.bat first.\n\n" + str(e)[:300])
        ctx = browser.new_context(locale="fa-IR", viewport={"width": 1400, "height": 900})
        page = ctx.new_page()
        log("Opening the archive page...")
        page.goto(archive_url, wait_until="domcontentloaded", timeout=120000)
        try:
            page.wait_for_selector('a[href*="/episode/0x"]', timeout=90000)
        except PWTimeout:
            browser.close()
            raise RuntimeError("No episodes appeared on that page. Check the link, or tick "
                               "'Show browser window' to see what the page is doing "
                               "(login, captcha, VPN needed...).")
        page.wait_for_timeout(1500)
        page.evaluate("window.scrollTo(0, 0)")
        stable, last, logged, start = 0, (0, 0), 0, time.time()
        while stable < 6 and time.time() - start < 900:
            merge(found, page.evaluate(SCAN_JS))
            page.evaluate("window.scrollBy(0, window.innerHeight * 0.6)")
            page.wait_for_timeout(500)
            if len(found) != logged:
                logged = len(found); log(f"Found {logged} episodes so far...")
            if page.evaluate("window.innerHeight + window.scrollY >= document.body.scrollHeight - 5"):
                page.wait_for_timeout(2000)
                merge(found, page.evaluate(SCAN_JS))
                state = (page.evaluate("document.body.scrollHeight"), len(found))
                stable = stable + 1 if state == last else 0
                last = state
        program = page.evaluate("((document.querySelector('h1') || {}).innerText || document.title || '')")
        browser.close()
    program = re.sub(r"^\s*آرشیو( پخش)?( برنامه)?\s*", "", program.split("|")[0]).strip()
    return found, safe(program.translate(DIGITS))

# ---------------------------------------------------------------- GUI
def run_gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox

    root = tk.Tk()
    root.title("Telewebion -> IDM")
    root.geometry("860x640")
    msgs = queue.Queue()
    state = {"items": [], "program": ""}

    archive = tk.StringVar(); dl = tk.StringVar(); folder = tk.StringVar()
    show = tk.BooleanVar(value=False); newest = tk.BooleanVar(value=True)

    frm = ttk.Frame(root, padding=12); frm.pack(fill="both", expand=True)
    frm.columnconfigure(1, weight=1)
    ttk.Label(frm, text="Archive page link").grid(row=0, column=0, sticky="w", pady=3)
    ttk.Entry(frm, textvariable=archive).grid(row=0, column=1, columnspan=2, sticky="ew", pady=3)
    ttk.Label(frm, text="One download link").grid(row=1, column=0, sticky="w", pady=3)
    ttk.Entry(frm, textvariable=dl).grid(row=1, column=1, columnspan=2, sticky="ew", pady=3)
    ttk.Label(frm, text="Save downloads to").grid(row=2, column=0, sticky="w", pady=3)
    ttk.Entry(frm, textvariable=folder).grid(row=2, column=1, sticky="ew", pady=3)
    ttk.Button(frm, text="Browse...", command=lambda: folder.set(
        filedialog.askdirectory() or folder.get())).grid(row=2, column=2, padx=(6, 0))
    ttk.Checkbutton(frm, text="Show browser window (use if collecting fails)", variable=show
                    ).grid(row=3, column=1, sticky="w")
    ttk.Checkbutton(frm, text="Page lists newest episode first (normal - leave ticked)", variable=newest
                    ).grid(row=4, column=1, sticky="w")

    bar = ttk.Frame(frm); bar.grid(row=5, column=0, columnspan=3, sticky="w", pady=8)
    b_collect = ttk.Button(bar, text="1. Collect episodes")
    b_idm = ttk.Button(bar, text="2. Add to IDM queue", state="disabled")
    b_ps1 = ttk.Button(bar, text="Save .ps1 file instead", state="disabled")
    for b in (b_collect, b_idm, b_ps1):
        b.pack(side="left", padx=(0, 8))

    lb_frame = ttk.Frame(frm); lb_frame.grid(row=6, column=0, columnspan=3, sticky="nsew")
    frm.rowconfigure(6, weight=1)
    lb = tk.Listbox(lb_frame, height=14); sb = ttk.Scrollbar(lb_frame, command=lb.yview)
    lb.config(yscrollcommand=sb.set); sb.pack(side="right", fill="y"); lb.pack(side="left", fill="both", expand=True)
    status = tk.StringVar(value="Paste the two links, then click 'Collect episodes'.")
    ttk.Label(frm, textvariable=status, wraplength=800).grid(row=7, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def log(m): msgs.put(("log", m))
    def set_buttons(on):
        b_collect.config(state="normal" if on else "disabled")
        for b in (b_idm, b_ps1):
            b.config(state="normal" if on and state["items"] else "disabled")

    def poll():
        try:
            while True:
                kind, val = msgs.get_nowait()
                if kind == "log": status.set(val)
                elif kind == "error":
                    set_buttons(True); status.set("Failed."); messagebox.showerror("Problem", val)
                elif kind == "collected":
                    found, program = val
                    state["items"] = make_items(found, state["cfg"], newest.get())
                    state["program"] = program or "Telewebion"
                    if not folder.get().strip():
                        folder.set(str(Path.home() / "Downloads" / state["program"]))
                    lb.delete(0, "end")
                    for it in state["items"]: lb.insert("end", it["name"])
                    set_buttons(True)
                    status.set(f"Found {len(state['items'])} episodes. Check the list (top = file 1 = oldest), "
                               "then click 'Add to IDM queue'.")
                elif kind == "added":
                    set_buttons(True)
                    status.set(f"Done - {val} downloads are in IDM's queue (not started). Open IDM and start them.")
        except queue.Empty:
            pass
        root.after(150, poll)

    def start_collect():
        try:
            if not archive.get().strip(): raise ValueError("Paste the archive page link first.")
            state["cfg"] = parse_download_link(dl.get())
        except ValueError as e:
            messagebox.showerror("Check your links", str(e)); return
        state["items"] = []; lb.delete(0, "end"); set_buttons(False)
        def work():
            try:
                msgs.put(("collected", collect_episodes(archive.get().strip(), show.get(), log)))
            except Exception as e:
                msgs.put(("error", str(e)))
        threading.Thread(target=work, daemon=True).start()

    def out_dir():
        d = folder.get().strip() or str(Path.home() / "Downloads" / state["program"])
        folder.set(d); return d

    def start_idm():
        idm = find_idm()
        if not idm:
            idm = filedialog.askopenfilename(title="Find IDMan.exe", filetypes=[("IDMan.exe", "IDMan.exe")])
            if not idm: return
        d = out_dir(); set_buttons(False)
        def work():
            try:
                add_to_idm(state["items"], d, idm, log)
                msgs.put(("added", len(state["items"])))
            except Exception as e:
                msgs.put(("error", str(e)))
        threading.Thread(target=work, daemon=True).start()

    def save_ps1():
        d = out_dir()
        path = APP_DIR / f"add_to_idm_{safe(state['program']) or 'series'}.ps1"
        path.write_text(build_ps1(state["items"], d), encoding="utf-8-sig")
        status.set(f"Saved {path}")
        messagebox.showinfo("Saved", f"Saved:\n{path}\n\nRight-click it -> Run with PowerShell.")
        try: os.startfile(APP_DIR)
        except Exception: pass

    b_collect.config(command=start_collect); b_idm.config(command=start_idm); b_ps1.config(command=save_ps1)
    poll(); root.mainloop()

if __name__ == "__main__":
    run_gui()
