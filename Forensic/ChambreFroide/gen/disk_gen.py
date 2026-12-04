#!/usr/bin/env python3
"""Supervisor disk image: python3 gen/disk_gen.py <out_dir> -> superviseur.img.gz"""
import base64
import gzip
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zlib
from datetime import datetime, timedelta, timezone

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import scenario as sc  # noqa: E402

UTC = timezone.utc
INSTALL_TS = int(datetime(2026, 3, 12, 9, 0, tzinfo=UTC).timestamp())
MKFS_TS = int(datetime(2026, 10, 11, 23, 30, tzinfo=UTC).timestamp())
UUID = "6f1c2b8e-1a2d-4c3b-9e4f-0a1b2c3d4e5f"
SYNC = "var/lib/givrex/.cache/sync.py"
CRON = "etc/cron.d/givrex-sync"
LOCAL_PING_UA = "givrex-selfcheck/1.0"


def obfuscate(src: str) -> str:
    blob = base64.b64encode(zlib.compress(src.encode(), 9)).decode()
    return f'import zlib,base64;exec(zlib.decompress(base64.b64decode("{blob}")))\n'


def _fmt(r):
    local = r["ts"] + sc.LOG_TZ_OFFSET
    stamp = local.strftime("%d/%b/%Y:%H:%M:%S") + " +0200"
    path = r["path"] + ("?" + r["query"] if r["query"] else "")
    return (f'{r["client"]} - - [{stamp}] "{r["method"]} {path} HTTP/1.1" '
            f'{r["status"]} {len(r["response_body"].encode())} "-" "{r["headers"]["User-Agent"]}"')


def access_log():
    entries = [(r["ts"], _fmt(r)) for r in sc.HTTP_REQUESTS]
    # extra legit noise: loopback self-checks every 15 min, ~2 h up to the capture end
    t = sc.WINDOW_START - timedelta(minutes=20)
    while t <= sc.WINDOW_END:
        r = {"ts": t, "client": "127.0.0.1", "method": "GET", "path": "/cgi-bin/health.cgi",
             "query": "", "status": 200, "response_body": "OK\n",
             "headers": {"User-Agent": LOCAL_PING_UA}}
        entries.append((t, _fmt(r)))
        t += timedelta(minutes=15)
    entries.sort(key=lambda e: (e[0], e[1]))
    return "\n".join(e[1] for e in entries) + "\n", entries[-1][0]


def _first_post(n=0):
    posts = [r for r in sc.HTTP_REQUESTS if r["method"] == "POST" and r["client"] == sc.ATTACKER_IP]
    return posts[n]["ts"]


def _put(root, rel, data, mode, ts):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode()
    p.write_bytes(data)
    os.chmod(p, mode)
    return p, ts


def _stage(root):
    shutil.copytree(HERE / "rootfs", root, dirs_exist_ok=True)
    times = {}
    for p in root.rglob("*"):
        if p.is_file():
            exe = "cgi-bin" in p.parts or p.parent.name == "bin"
            os.chmod(p, 0o755 if exe else 0o644)
            times[p] = INSTALL_TS
    times[root / "home/maint/.bash_history"] = int(datetime(2026, 10, 9, 15, 12, tzinfo=UTC).timestamp())
    os.chmod(root / "home/maint/.bash_history", 0o600)
    for d in ("var/log/lighttpd", "var/lib/givrex/.cache", "etc/cron.d", "tmp", "root"):
        (root / d).mkdir(parents=True, exist_ok=True)
    os.chmod(root / "tmp", 0o1777)
    os.chmod(root / "root", 0o700)

    log, last = access_log()
    items = [
        _put(root, "var/log/lighttpd/access.log", log, 0o644, int(last.timestamp())),
        _put(root, SYNC, obfuscate((HERE / "sync_template.py").read_text()), 0o755,
             int(_first_post(0).timestamp()) + 1),
        _put(root, CRON, f"{sc.CRON_SCHEDULE} root python3 /var/lib/givrex/.cache/sync.py\n", 0o644,
             int(_first_post(1).timestamp()) + 1),
        _put(root, "var/lib/givrex/.cache/.done", "", 0o644,
             int(sc.SABOTAGE_END.timestamp()) + 1),
    ]
    for p, ts in items:
        times[p] = ts
    for p, ts in times.items():
        os.utime(p, (ts, ts))
    # directories: install time, except the ones the attacker touched
    for d in sorted((p for p in root.rglob("*") if p.is_dir()), reverse=True):
        newest = max((times.get(c, INSTALL_TS) for c in d.iterdir()), default=INSTALL_TS)
        os.utime(d, (newest, newest))
    os.utime(root, (INSTALL_TS, INSTALL_TS))


def build(out) -> None:
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    img = out / "superviseur.img"
    img.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp) / "root"
        root.mkdir()
        _stage(root)
        if os.geteuid() == 0:
            for p in [root, *root.rglob("*")]:
                os.chown(p, 0, 0, follow_symlinks=False)
            os.chown(root / "var/www", 0, 0)
        env = dict(os.environ, E2FSPROGS_FAKE_TIME=str(MKFS_TS), TZ="UTC")
        subprocess.run(
            ["mkfs.ext4", "-q", "-F", "-d", str(root), "-L", "givrex-root", "-U", UUID,
             "-E", f"hash_seed={UUID},root_owner=0:0", "-b", "4096", str(img), "64M"],
            check=True, env=env)
        # mke2fs -d copies each staged file's ctime from stat(), i.e. the wall clock
        # of the build: pin ctime/crtime/atime to the file mtime for a reproducible image.
        cmds = []
        for p in [root, *root.rglob("*")]:
            rel = "/" + str(p.relative_to(root)) if p != root else "/"
            ts = int(p.stat().st_mtime)
            cmds += [f'sif "{rel}" {f} @{ts}' for f in ("ctime", "crtime", "atime")]
        cmds += [f'sif /lost+found {f} @{MKFS_TS}' for f in ("ctime", "crtime", "atime", "mtime")]
        subprocess.run(["debugfs", "-w", "-f", "-", str(img)], input="\n".join(cmds) + "\n",
                       text=True, check=True, env=env, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    with open(img, "rb") as f, open(out / "superviseur.img.gz", "wb") as g:
        with gzip.GzipFile(filename="", mode="wb", fileobj=g, mtime=0, compresslevel=9) as z:
            shutil.copyfileobj(f, z)
    img.unlink()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: disk_gen.py <out_dir>")
    build(sys.argv[1])
