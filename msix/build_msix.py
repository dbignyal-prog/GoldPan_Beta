r"""
Builds the Microsoft Store (MSIX) package for Goldpan. Run on Windows 10/11 after PyInstaller
(build_msix.bat does both).

  python msix\build_msix.py               build installer_out\<name>_<version>_x64.msix
  python msix\build_msix.py --register    install the unpacked app locally to test it (Developer Mode must be on)
  python msix\build_msix.py --unregister  remove the local test install
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.dom import minidom
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = os.environ.get("APP_NAME", "Goldpan_03_Beta")
DIST = ROOT / "dist" / APP_NAME
LAYOUT = ROOT / "msix_layout"
OUT = ROOT / "installer_out"
TEMPLATE = Path(__file__).resolve().parent / "AppxManifest.xml.template"
IDS = Path(__file__).resolve().parent / "store_ids.txt"
DESCRIPTION = "Fast, offline data extraction from receipts and bank statements. One row per picture or PDF."


def fail(msg, code=1):
    print("\n*** " + msg)
    sys.exit(code)


def read_ids():
    ids = {  # test-only defaults, used until you create store_ids.txt
        "IDENTITY_NAME": "AppliedAIMates.GoldpanTest",
        "PUBLISHER": "CN=AppliedAIMatesTest",
        "PUBLISHER_DISPLAY_NAME": "Applied AI Mates",
        "DISPLAY_NAME": APP_NAME,
        "VERSION": "1.0.0.0",
    }
    if IDS.exists():
        for line in IDS.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                ids[k.strip()] = v.strip()
    else:
        print("NOTE: msix\\store_ids.txt not found - using TEST identity values. "
              "Fine for local testing; the Store will reject this package.")
    if not re.fullmatch(r"[1-9]\d*\.\d+\.\d+\.0", ids["VERSION"]):
        fail(f"VERSION must be four numbers, first not 0, last exactly 0 (e.g. 1.0.0.0). Got: {ids['VERSION']}")
    return ids


def make_assets(dest):
    from PIL import Image, ImageDraw, ImageFont
    dest.mkdir(parents=True, exist_ok=True)
    logo = ROOT / "logo.png"
    if not logo.exists():
        print("NOTE: no logo.png next to goldpan.py - generating a PLACEHOLDER icon. "
              "Add your logo.png and rebuild before submitting to the Store.")

    def tile(size):
        if logo.exists():
            src = Image.open(logo).convert("RGBA")
            src.thumbnail((int(size * 0.85), int(size * 0.85)), Image.LANCZOS)
            im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            im.paste(src, ((size - src.width) // 2, (size - src.height) // 2), src)
            return im
        im = Image.new("RGBA", (size, size), (31, 58, 95, 255))
        d = ImageDraw.Draw(im)
        font = None
        for f in ("C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
            try:
                font = ImageFont.truetype(f, int(size * 0.6))
                break
            except OSError:
                pass
        font = font or ImageFont.load_default()
        b = d.textbbox((0, 0), "G", font=font)
        d.text(((size - (b[2] - b[0])) / 2 - b[0], (size - (b[3] - b[1])) / 2 - b[1]), "G",
               fill=(255, 255, 255, 255), font=font)
        return im

    for name, size in {"StoreLogo.png": 50, "Square44x44Logo.png": 44, "Square150x150Logo.png": 150}.items():
        tile(size).save(dest / name)


def find_makeappx():
    p = shutil.which("makeappx")
    if p:
        return p
    hits = []
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if base:
            hits += glob.glob(os.path.join(base, "Windows Kits", "10", "bin", "*", "x64", "makeappx.exe"))
    return sorted(hits)[-1] if hits else None


def build():
    exe = f"{APP_NAME}.exe"
    if not (DIST / exe).exists():
        fail(f"Cannot find {DIST / exe}. Run build_msix.bat (it runs PyInstaller first).")
    ids = read_ids()
    if LAYOUT.exists():
        shutil.rmtree(LAYOUT)
    shutil.copytree(DIST, LAYOUT)
    make_assets(LAYOUT / "Assets")
    values = {"IDENTITY_NAME": ids["IDENTITY_NAME"], "PUBLISHER": ids["PUBLISHER"],
              "PUBLISHER_DISPLAY_NAME": ids["PUBLISHER_DISPLAY_NAME"], "DISPLAY_NAME": ids["DISPLAY_NAME"],
              "VERSION": ids["VERSION"], "EXECUTABLE": exe, "DESCRIPTION": DESCRIPTION}
    xml = TEMPLATE.read_text(encoding="utf-8")
    for k, v in values.items():
        xml = xml.replace("{{" + k + "}}", escape(v, {'"': "&quot;"}))
    (LAYOUT / "AppxManifest.xml").write_text(xml, encoding="utf-8")
    try:
        minidom.parseString(xml.encode("utf-8"))
    except Exception as e:
        fail(f"The generated manifest is not valid XML: {e}")
    print(f"Layout ready: {LAYOUT}")

    mk = find_makeappx()
    if not mk:
        fail("makeappx.exe not found. Install the Windows 10/11 SDK (the signing tools for desktop apps include it): "
             "https://developer.microsoft.com/windows/downloads/windows-sdk/  - then run this again.", 2)
    OUT.mkdir(exist_ok=True)
    pkg = OUT / f"{APP_NAME}_{ids['VERSION']}_x64.msix"
    r = subprocess.run([mk, "pack", "/d", str(LAYOUT), "/p", str(pkg), "/o"])
    if r.returncode != 0:
        fail("makeappx failed - scroll up for the first error and send it to Claude.")
    print(f"\nDONE: {pkg}\nUpload this file in Partner Center (see msix\\README_MSIX.md).")


def ps(cmd):
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--register", action="store_true")
    ap.add_argument("--unregister", action="store_true")
    a = ap.parse_args()
    if a.register:
        if not (LAYOUT / "AppxManifest.xml").exists():
            fail("Build first (build_msix.bat), then run --register.")
        ps(f"Add-AppxPackage -Register '{LAYOUT / 'AppxManifest.xml'}'")
        print("Installed for testing: find it in the Start menu. Turn Wi-Fi off and try it.")
    elif a.unregister:
        ps(f"Get-AppxPackage -Name '{read_ids()['IDENTITY_NAME']}' | Remove-AppxPackage")
    else:
        build()
