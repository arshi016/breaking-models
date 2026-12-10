#!/usr/bin/env python3
"""make_zip.py: build 08-steal-and-stop.zip for the speaker's repo and for the room.

    python3 tools/make_zip.py             (Windows: py tools/make_zip.py)
    python3 tools/make_zip.py --out some/folder/08-steal-and-stop.zip

The zip holds this folder under one top folder "08-steal-and-stop/" and leaves out:
  results/ contents (only results/.gitkeep stays), __pycache__, *.pyc, .DS_Store,
  any _design folder, earlier zips, editor leftovers.
It is deterministic (fixed timestamps, sorted names), then unzips itself into a temp folder and
runs `lab.py check` there as a smoke test (skip with --no-verify).
It NEVER pushes or publishes anything: it only writes one .zip file on this computer.
Standard library only. Python 3.9+.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.path.dirname(HERE)
TOP = os.path.basename(LAB_DIR) if os.path.basename(LAB_DIR) == "08-steal-and-stop" else "08-steal-and-stop"
ZIP_NAME = "08-steal-and-stop.zip"
FIXED_TIME = (2026, 12, 8, 0, 0, 0)          # same bytes every build

SKIP_DIRS = {"__pycache__", "_design", ".git", ".idea", ".vscode"}
SKIP_FILES = {".DS_Store", "Thumbs.db"}
SKIP_SUFFIX = (".pyc", ".pyo", ".zip", ".swp", ".tmp", ".bak")
# never ship anything that looks like a credential
SUSPICIOUS = (".env", ".pem", ".key", "id_rsa", "credentials")


def collect(root):
    """Return a sorted list of (absolute path, name inside the zip)."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        rel_dir = "" if rel_dir == "." else rel_dir.replace(os.sep, "/")
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for fn in sorted(filenames):
            if fn in SKIP_FILES or fn.endswith(SKIP_SUFFIX):
                continue
            rel = (rel_dir + "/" + fn) if rel_dir else fn
            if rel.split("/")[0] == "results" and rel != "results/.gitkeep":
                continue                       # results contents are generated on each laptop
            out.append((os.path.join(dirpath, fn), rel))
    return sorted(out, key=lambda t: t[1])


def build(zip_path, root):
    files = collect(root)
    bad = [rel for _p, rel in files if any(s in os.path.basename(rel).lower() for s in SUSPICIOUS)]
    if bad:
        raise SystemExit("refusing to zip files that look like credentials: %s" % ", ".join(bad))
    names = [rel for _p, rel in files]
    if "lab.py" not in names:
        raise SystemExit("lab.py not found next to tools/: wrong folder?")
    tmp_path = zip_path + ".part"
    with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        if "results/.gitkeep" not in names:      # keep the empty results/ folder in the zip
            info = zipfile.ZipInfo(TOP + "/results/.gitkeep", FIXED_TIME)
            info.external_attr = 0o644 << 16
            z.writestr(info, b"")
        for path, rel in files:
            info = zipfile.ZipInfo(TOP + "/" + rel, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if rel.endswith(".py") and rel in ("lab.py",) or rel.startswith("tools/") else 0o644
            info.external_attr = mode << 16
            with open(path, "rb") as f:
                z.writestr(info, f.read())
    os.replace(tmp_path, zip_path)
    return names


def verify(zip_path, with_smoke_test):
    with zipfile.ZipFile(zip_path) as z:
        bad = z.testzip()
        if bad:
            raise SystemExit("zip is corrupt at %s" % bad)
        names = z.namelist()
        leaks = [n for n in names if "__pycache__" in n or "/_design/" in n or n.endswith(".pyc")
                 or (n.startswith(TOP + "/results/") and not n.endswith("/results/.gitkeep"))]
        if leaks:
            raise SystemExit("zip contains files it must not contain: %s" % ", ".join(leaks[:5]))
        if not with_smoke_test:
            return "structure ok"
        tmp = tempfile.mkdtemp(prefix="chailab-zip-")
        try:
            z.extractall(tmp)
            lab = os.path.join(tmp, TOP)
            r = subprocess.run([sys.executable, "lab.py", "check"], cwd=lab, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=120, universal_newlines=True)
            text = r.stdout
            if r.returncode != 0 or "READY" not in text:
                raise SystemExit("smoke test failed: `lab.py check` inside the unzipped copy said:\n" + text[-800:])
            return "structure ok, `lab.py check` printed READY inside an unzipped copy"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    ap = argparse.ArgumentParser(description="Build %s (no results contents, no __pycache__, no _design). "
                                 "Never pushes or publishes." % ZIP_NAME)
    ap.add_argument("--out", default=None, metavar="FILE",
                    help="where to write the zip (default: next to this lab folder, in labs/)")
    ap.add_argument("--no-verify", action="store_true", help="skip the unzip-and-run smoke test")
    args = ap.parse_args(argv)
    out = os.path.abspath(args.out) if args.out else os.path.join(os.path.dirname(LAB_DIR), ZIP_NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    names = build(out, LAB_DIR)
    with open(out, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()[:16]
    msg = verify(out, not args.no_verify)
    print("wrote %s" % out)
    print("  %d files, %d bytes, sha256 %s" % (len(names), os.path.getsize(out), digest))
    print("  checked: %s" % msg)
    print("  left out: results/ contents, __pycache__, _design, *.pyc, earlier zips")
    print("  this script never pushes or publishes; you push to GitHub yourself")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
