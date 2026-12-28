"""
Goldpan_03_Beta - fast, offline data extraction from receipts and bank statements.
Give it a folder of pictures / PDFs and the columns you want; get one row per file.
Everything runs on your computer.

Copyright 2026 Applied AI Mates - https://appliedaimates.au
Licensed under the Apache License, Version 2.0 (see LICENSE).

Column syntax (one per line):
    Total                      -> built-in smart field, or "find label, take value"
    Reference No | \\d{6,}      -> label search, then value must match your regex

Optional add-on hook: run_ui(extension) lets a separate build add a status banner
and buttons (for example a licensing layer) without changing this file.
"""
import csv
import datetime as dt
import multiprocessing as mp
import os
import queue
import re
import sys
import threading
import webbrowser
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

APP_NAME = "Goldpan_03_Beta"
APP_VERSION = "0.3.0-beta"
COMPANY = "Applied AI Mates"
COMPANY_TAGLINE = "Workflow automation for accounting and professional services firms"
COMPANY_URL = "https://appliedaimates.au"
COMPANY_EMAIL = "info@appliedaimates.au"
COMPANY_ABN = "89 962 019 108"
BRAND_COLOUR = "#1F3A5F"   # header bar colour - change to match your brand
BRAND_TEXT = "#FFFFFF"

# A windowed (no-console) Windows app has no stdout/stderr; libraries that log would crash.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

IMG_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".pdf"}

# --------------------------------------------------------------------------
# OCR engine (runs inside worker processes)
# --------------------------------------------------------------------------
_ocr = None
MAX_OCR_PAGES = 10  # per scanned PDF; text-based PDFs are always read in full


def _engine():
    """Load the OCR model lazily, so text-only PDFs never pay the start-up cost."""
    global _ocr
    if _ocr is None:
        try:  # official Windows builds of ONNX Runtime emit optional diagnostic events by default
            import onnxruntime
            onnxruntime.disable_telemetry_events()
        except Exception:
            pass
        from rapidocr import RapidOCR
        _ocr = RapidOCR()
    return _ocr


def _init_worker():
    pass


def _group_lines(items):
    """Merge word/box fragments into reading-order lines."""
    items.sort(key=lambda i: i["cy"])
    rows = []
    for it in items:
        if rows and abs(it["cy"] - rows[-1]["cy"]) <= 0.5 * max(rows[-1]["h"], it["h"], 1):
            rows[-1]["items"].append(it)
        else:
            rows.append({"cy": it["cy"], "h": it["h"], "items": [it]})
    lines = []
    for r in rows:
        r["items"].sort(key=lambda i: i["x0"])
        lines.append({"text": " ".join(i["text"] for i in r["items"]),
                      "conf": sum(i["conf"] for i in r["items"]) / len(r["items"])})
    return lines


def ocr_lines(src):
    """OCR an image (path or numpy array) -> list of {'text','conf'} lines."""
    out = _engine()(src)
    if out is None or out.boxes is None or len(out.txts) == 0:
        return []
    items = []
    for box, text, score in zip(out.boxes, out.txts, out.scores):
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        items.append({"text": text, "conf": float(score), "x0": min(xs),
                      "cy": (min(ys) + max(ys)) / 2, "h": max(ys) - min(ys)})
    return _group_lines(items)


def pdf_lines(path):
    """Text PDFs: read embedded text directly (instant, exact) with pdfplumber.
    Scanned pages (no embedded text): render with pypdfium2 and OCR."""
    import pdfplumber
    lines, ocr_done, renderer = [], 0, None
    try:
        with pdfplumber.open(path) as pdf:
            for i, page in enumerate(pdf.pages):
                words = page.extract_words()
                if len(words) >= 5:
                    items = [{"text": w["text"], "conf": 1.0, "x0": w["x0"],
                              "cy": (w["top"] + w["bottom"]) / 2,
                              "h": w["bottom"] - w["top"]} for w in words]
                    lines += _group_lines(items)
                elif ocr_done < MAX_OCR_PAGES:
                    if renderer is None:
                        import pypdfium2 as pdfium
                        renderer = pdfium.PdfDocument(path)
                    # to_numpy() gives BGR, which is what the OCR engine expects
                    img = renderer[i].render(scale=150 / 72).to_numpy()
                    lines += ocr_lines(img)
                    ocr_done += 1
                page.flush_cache()
    finally:
        if renderer is not None:
            renderer.close()
    return lines


def get_lines(path):
    return pdf_lines(path) if str(path).lower().endswith(".pdf") else ocr_lines(str(path))


# --------------------------------------------------------------------------
# Field extraction (pure Python, instant)
# --------------------------------------------------------------------------
MONEY = r"-?\$?\s?\d[\d,]*\.\d{2}"
MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
DATE_RE = (r"\b\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}\b|"
           r"\b\d{1,2}\s+" + MONTHS + r"\.?,?\s+\d{2,4}\b")


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def to_money(s):
    m = re.findall(MONEY, s)
    return m


def money_val(s):
    try:
        return float(re.sub(r"[^\d.\-]", "", s))
    except ValueError:
        return 0.0


def label_value(lines, label, value_re=None):
    """Find `label` in a line; value = text after it, else the next line."""
    lab = label.lower().strip()
    for i, l in enumerate(lines):
        t = l["text"]
        idx = t.lower().find(lab)
        if idx < 0:
            continue
        rest = t[idx + len(lab):].lstrip(" :-\u2013\t").strip()
        cands = [rest] + ([lines[i + 1]["text"]] if i + 1 < len(lines) else [])
        for c in cands:
            if value_re:
                m = re.search(value_re, c, re.I)
                if m:
                    return m.group(0).strip()
            elif c:
                return c
    return ""


def f_date(lines, full):
    m = re.search(DATE_RE, full, re.I)
    return m.group(0) if m else ""


def f_total(lines, full):
    best = None
    for l in lines:
        t = l["text"].lower()
        if "total" in t and "sub" not in t and "gst" not in t and "tax" not in t:
            for m in to_money(l["text"]):
                v = money_val(m)
                if best is None or v > best[0]:
                    best = (v, m)
    if best:
        return best[1].replace(" ", "")
    allm = [(money_val(m), m) for m in to_money(full)]
    return max(allm)[1].replace(" ", "") if allm else ""


def f_gst(lines, full):
    for l in lines:
        if re.search(r"\b(gst|tax|vat)\b", l["text"], re.I):
            m = to_money(l["text"])
            if m:
                return m[-1].replace(" ", "")
    return ""


def f_merchant(lines, full):
    for l in lines[:8]:
        t = l["text"].strip()
        if len(re.findall(r"[A-Za-z]", t)) >= 3 and not re.search(DATE_RE, t) \
                and not re.search(r"receipt|tax invoice|statement", t, re.I):
            return t
    return ""


def f_abn(lines, full):
    m = re.search(r"ABN[:\s.]*((?:\d\s?){11})", full, re.I)
    return re.sub(r"\s", "", m.group(1)) if m else ""


def f_bsb(lines, full):
    m = re.search(r"\b\d{3}[- ]\d{3}\b", full)
    return m.group(0) if m else ""


def f_acct(lines, full):
    return label_value(lines, "account number", r"\d[\d ]{4,12}\d") or \
        label_value(lines, "account no", r"\d[\d ]{4,12}\d") or \
        label_value(lines, "account", r"\d[\d ]{4,12}\d")


def f_period(lines, full):
    m = re.search(r"(" + DATE_RE + r")\s*(?:to|-|\u2013|until)\s*(" + DATE_RE + r")", full, re.I)
    return m.group(0) if m else ""


def balance(label):
    return lambda lines, full: label_value(lines, label, MONEY)


BUILTIN = {}
for k in ("date", "transactiondate", "purchasedate", "invoicedate", "statementdate"):
    BUILTIN[k] = f_date
for k in ("total", "totalamount", "amount", "amountpaid", "grandtotal", "amountdue"):
    BUILTIN[k] = f_total
for k in ("gst", "tax", "vat", "gstamount"):
    BUILTIN[k] = f_gst
for k in ("merchant", "vendor", "store", "supplier", "shop", "businessname", "payee"):
    BUILTIN[k] = f_merchant
BUILTIN.update({
    "abn": f_abn, "bsb": f_bsb,
    "accountnumber": f_acct, "accountno": f_acct, "account": f_acct,
    "statementperiod": f_period, "period": f_period,
    "openingbalance": balance("opening balance"),
    "closingbalance": balance("closing balance"),
})


def parse_columns(text):
    cols = []
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        name, _, rx = raw.partition("|")
        cols.append((name.strip(), rx.strip() or None))
    return cols


def extract_fields(lines, columns):
    full = "\n".join(l["text"] for l in lines)
    out = {}
    for name, rx in columns:
        val = ""
        if rx:
            val = label_value(lines, name, rx)
            if not val:
                m = re.search(rx, full, re.I)
                val = m.group(0) if m else ""
        elif norm(name) in BUILTIN:
            val = BUILTIN[norm(name)](lines, full)
        else:
            val = label_value(lines, name)
        out[name] = val
    return out


def process_one(path, columns):
    row = {"File": os.path.basename(path)}
    try:
        lines = get_lines(path)
        row.update(extract_fields(lines, columns))
        conf = sum(l["conf"] for l in lines) / len(lines) if lines else 0
        row["OCR confidence"] = round(conf, 2)
        missing = any(not row.get(n) for n, _ in columns)
        row["Review"] = "Yes" if (missing or conf < 0.85) else ""
    except Exception as e:  # keep the batch going
        for n, _ in columns:
            row.setdefault(n, "")
        row["OCR confidence"] = 0
        row["Review"] = f"Error: {type(e).__name__}: {e}"
    return row


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------
def _resource(name):
    """Find a bundled file (logo.png) next to the script or inside the packaged app."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    p = base / name
    return p if p.exists() else None


# Banner colours for the optional add-on hook (level -> colour); unknown levels are red.
LEVEL_COLOURS = {"neutral": "#E2E3E5", "ok": "#E6F4EA", "info": "#E7F0FA", "warn": "#FFF3CD",
                 "block": "#F8D7DA"}


def run_ui(extension=None):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    try:  # crisp text on high-DPI Windows screens instead of a blurry, oversized window
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    root.title(f"{APP_NAME} - {COMPANY}")
    # Size everything for the screen: display scaling (125%, 150%...) and small laptop screens.
    scale = max(1.0, float(root.tk.call("tk", "scaling")) * 72 / 96)
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    win_w, win_h = min(int(1050 * scale), int(sw * 0.92)), min(int(720 * scale), int(sh * 0.88))
    root.geometry(f"{win_w}x{win_h}+{max(0, (sw - win_w) // 2)}+{max(0, (sh - win_h) // 4)}")
    root.minsize(min(int(760 * scale), win_w), min(int(520 * scale), win_h))
    ttk.Style(root).configure("Treeview", rowheight=int(22 * scale))
    ext = extension  # optional add-on (None in the open-source build)

    folder = tk.StringVar()
    results, q = [], queue.Queue()
    state = {"cols": [], "running": False, "ext": None}

    # ---------------- handlers ----------------
    def refresh_extension():
        """Optional add-on hook (e.g. a licensing layer in a separate build)."""
        if ext is None:
            if not state["running"]:
                run_btn.config(state="normal")
            return None
        st = ext.status()
        state["ext"] = st
        colour = LEVEL_COLOURS.get(getattr(st, "level", "block"), "#F8D7DA")
        banner.config(bg=colour)
        banner_lbl.config(bg=colour, text=st.message)
        if not state["running"]:
            run_btn.config(state="normal" if st.allowed else "disabled")
        return st

    def about():
        extra = ""
        if ext is not None and hasattr(ext, "about_text"):
            extra = "\n\n" + ext.about_text()
        messagebox.showinfo(
            "About",
            f"{APP_NAME}  v{APP_VERSION}\n\n"
            f"{COMPANY}\n{COMPANY_TAGLINE}\nABN {COMPANY_ABN}\n"
            f"{COMPANY_URL}\n{COMPANY_EMAIL}\n\n"
            "Open source (Apache-2.0). Everything runs on your computer - "
            f"your documents are never uploaded.{extra}")

    # ---------------- header / branding ----------------
    header = tk.Frame(root, bg=BRAND_COLOUR)
    header.pack(fill="x")
    lp = _resource("logo.png")
    if lp:
        try:
            img = tk.PhotoImage(file=str(lp))
            target = int(48 * scale)
            if img.height() > target + 8:
                img = img.subsample(max(1, round(img.height() / target)))
            root._logo = img  # keep a reference or Tk drops it
            tk.Label(header, image=img, bg=BRAND_COLOUR).pack(side="left", padx=(12, 4), pady=8)
        except Exception:
            pass
    titles = tk.Frame(header, bg=BRAND_COLOUR)
    titles.pack(side="left", padx=8, pady=8)
    tk.Label(titles, text=APP_NAME, bg=BRAND_COLOUR, fg=BRAND_TEXT,
             font=("Helvetica", 18, "bold")).pack(anchor="w")
    tk.Label(titles, text=f"by {COMPANY}  \u00b7  {COMPANY_TAGLINE}", bg=BRAND_COLOUR,
             fg="#C9D6E8", font=("Helvetica", 10)).pack(anchor="w")
    hb = tk.Frame(header, bg=BRAND_COLOUR)
    hb.pack(side="right", padx=12)
    ttk.Button(hb, text="About", command=about).pack(side="left", padx=2)
    ttk.Button(hb, text="Visit website", command=lambda: webbrowser.open(COMPANY_URL)).pack(side="left", padx=2)

    # ---------------- optional add-on banner (not shown in the open-source build) ----------------
    if ext is not None:
        banner = tk.Frame(root)
        banner.pack(fill="x")
        banner_lbl = tk.Label(banner, anchor="w", justify="left", padx=10, pady=6,
                              wraplength=int(640 * scale), fg="#1A1A1A")
        banner_lbl.pack(side="left", fill="x", expand=True)
        for label, fn in reversed(list(getattr(ext, "actions", []))):
            ttk.Button(banner, text=label,
                       command=lambda fn=fn: fn(root, refresh_extension)
                       ).pack(side="right", padx=4, pady=4)

    # ---------------- inputs ----------------
    top = ttk.Frame(root, padding=8)
    top.pack(fill="x")
    ttk.Label(top, text="Folder of pictures / PDFs:").grid(row=0, column=0, sticky="w")
    ttk.Entry(top, textvariable=folder).grid(row=0, column=1, sticky="ew", padx=6)
    ttk.Button(top, text="Browse...",
               command=lambda: folder.set(filedialog.askdirectory() or folder.get())
               ).grid(row=0, column=2)
    ttk.Label(top, text="Columns to extract\n(one per line):").grid(row=1, column=0, sticky="nw", pady=6)
    cols_box = tk.Text(top, height=6)
    cols_box.grid(row=1, column=1, sticky="ew", padx=6, pady=6)
    cols_box.insert("1.0", "Merchant\nDate\nTotal\nGST\nABN")
    top.columnconfigure(1, weight=1)

    btns = ttk.Frame(root, padding=(8, 0))
    btns.pack(fill="x")
    run_btn = ttk.Button(btns, text="Run")
    run_btn.pack(side="left")
    exp_btn = ttk.Button(btns, text="Export CSV / XLSX", state="disabled")
    exp_btn.pack(side="left", padx=6)
    status = tk.StringVar(value="Ready")
    ttk.Label(btns, textvariable=status).pack(side="left", padx=10)
    bar = ttk.Progressbar(root, mode="determinate")
    bar.pack(fill="x", padx=8, pady=6)

    footer = ttk.Label(
        root, font=("Helvetica", 9), anchor="center", justify="center", padding=(0, 4),
        wraplength=max(300, win_w - 30),
        text=f"\u00a9 {dt.date.today().year} {COMPANY}  \u00b7  ABN {COMPANY_ABN}  \u00b7  {COMPANY_EMAIL}"
             "  \u00b7  Runs entirely on your computer - your documents never leave it.")
    footer.pack(side="bottom", fill="x")

    tree = ttk.Treeview(root, show="headings")
    tree.pack(fill="both", expand=True, padx=8, pady=(0, 4))
    tree.tag_configure("review", background="#FFF3CD", foreground="#1A1A1A")

    def setup_tree(headers):
        tree["columns"] = headers
        for h in headers:
            tree.heading(h, text=h)
            tree.column(h, width=int({"File": 190, "Review": 420}.get(h, 140) * scale), anchor="w")

    def add_row(row, headers):
        tree.insert("", "end", values=[row.get(h, "") for h in headers],
                    tags=("review",) if row.get("Review") else ())

    def worker(files, columns):
        n = max(1, min((os.cpu_count() or 2) // 2, 8))
        try:
            with ProcessPoolExecutor(max_workers=n, initializer=_init_worker) as ex:
                futs = [ex.submit(process_one, str(f), columns) for f in files]
                for fu in as_completed(futs):
                    q.put(("row", fu.result()))
        except Exception as e:
            q.put(("fatal", str(e)))
        q.put(("done", None))

    def poll():
        headers = ["File"] + [c for c, _ in state["cols"]] + ["OCR confidence", "Review"]
        try:
            while True:
                kind, val = q.get_nowait()
                if kind == "row":
                    results.append(val)
                    add_row(val, headers)
                    bar["value"] = len(results)
                    status.set(f"{len(results)} / {int(bar['maximum'])} done")
                elif kind == "fatal":
                    messagebox.showerror("Error", val)
                elif kind == "done":
                    state["running"] = False
                    refresh_extension()
                    exp_btn.config(state="normal" if results else "disabled")
                    flagged = sum(1 for r in results if r.get("Review"))
                    status.set(f"Finished: {len(results)} files, {flagged} flagged for review (yellow)")
                    errs = [r for r in results if str(r.get("Review", "")).startswith("Error")]
                    if errs:
                        messagebox.showwarning(
                            "Some files failed",
                            f"{len(errs)} file(s) failed. First one:\n\n{errs[0]['File']}\n{errs[0]['Review']}")
                    return
        except queue.Empty:
            pass
        root.after(100, poll)

    def run():
        st = refresh_extension()
        if st is not None and not st.allowed:
            return messagebox.showwarning("Cannot run", st.message)
        p = Path(folder.get().strip())
        cols = parse_columns(cols_box.get("1.0", "end"))
        if not p.is_dir():
            return messagebox.showwarning("Folder", "Choose a valid folder.")
        if not cols:
            return messagebox.showwarning("Columns", "Add at least one column.")
        files = sorted(f for f in p.iterdir() if f.suffix.lower() in IMG_EXT)
        if not files:
            return messagebox.showinfo("Folder", "No images found in that folder.")
        results.clear()
        tree.delete(*tree.get_children())
        state["cols"] = cols
        setup_tree(["File"] + [c for c, _ in cols] + ["OCR confidence", "Review"])
        bar.config(maximum=len(files), value=0)
        state["running"] = True
        run_btn.config(state="disabled")
        exp_btn.config(state="disabled")
        status.set("Starting OCR engine...")
        threading.Thread(target=worker, args=(files, cols), daemon=True).start()
        poll()

    def export():
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv"), ("Excel", "*.xlsx")])
        if not path:
            return
        headers = ["File"] + [c for c, _ in state["cols"]] + ["OCR confidence", "Review"]
        rows = sorted(results, key=lambda r: r["File"])
        if path.lower().endswith(".xlsx"):
            try:
                from openpyxl import Workbook
                from openpyxl.styles import Font
            except ImportError:
                return messagebox.showerror("XLSX", "Run: pip install openpyxl (or save as CSV).")
            wb = Workbook()
            ws = wb.active
            ws.title = "Extracted data"
            ws.append(headers)
            for c in ws[1]:
                c.font = Font(bold=True)
            for r in rows:
                ws.append([r.get(h, "") for h in headers])
            ws.freeze_panes = "A2"
            for i, h in enumerate(headers, 1):
                width = max([len(str(h))] + [len(str(r.get(h, ""))) for r in rows]) + 2
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(width, 50)
            about_ws = wb.create_sheet("About")
            for line in [
                ("Generated by", f"{APP_NAME} v{APP_VERSION}"),
                ("By", COMPANY),
                ("Website", COMPANY_URL),
                ("Contact", COMPANY_EMAIL),
                ("Generated on", dt.date.today().isoformat()),
                ("Note", "Rows marked 'Yes' in the Review column should be checked against the source file."),
            ]:
                about_ws.append(line)
            about_ws.column_dimensions["A"].width = 16
            about_ws.column_dimensions["B"].width = 70
            wb.save(path)
        else:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(headers)
                for r in rows:
                    w.writerow([r.get(h, "") for h in headers])
        status.set(f"Saved {path}")

    run_btn.config(command=run)
    exp_btn.config(command=export)
    refresh_extension()
    root.mainloop()


def selftest(folder, out_csv):
    """Headless check used by the build pipeline: run the default columns over every file in a folder
    and write a CSV. Exit code 0 only if at least one file was read and none failed."""
    print(f"[selftest] start: {folder}", flush=True)
    cols = parse_columns("Merchant\nDate\nTotal\nGST\nABN")
    files = sorted(f for f in Path(folder).iterdir() if f.suffix.lower() in IMG_EXT)
    print(f"[selftest] {len(files)} files found", flush=True)
    rows = []
    for f in files:
        print(f"[selftest] reading {f.name}", flush=True)
        rows.append(process_one(str(f), cols))
    headers = ["File"] + [c for c, _ in cols] + ["OCR confidence", "Review"]
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(headers)
        for r in rows:
            w.writerow([r.get(h, "") for h in headers])
    failed = [r for r in rows if str(r.get("Review", "")).startswith("Error")]
    for r in failed:
        print(f"[selftest] FAILED {r['File']}: {r['Review']}", flush=True)
    print("[selftest] done", flush=True)
    return 0 if rows and not failed else 1


def main():
    mp.freeze_support()
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        if len(sys.argv) < 4:
            sys.exit(2)  # usage: --selftest <folder> <output.csv>; never open the window in test mode
        try:
            code = selftest(sys.argv[2], sys.argv[3])
        except Exception:
            import traceback
            traceback.print_exc()
            code = 3
        sys.exit(code)
    run_ui()


if __name__ == "__main__":
    main()
