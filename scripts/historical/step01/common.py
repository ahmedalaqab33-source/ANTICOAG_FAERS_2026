"""Shared helpers for ANTICOAG-FAERS 2026 STEP 01 scripts (read-only on sources)."""
import json, os, sys, time, hashlib, platform, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.abspath(os.path.join(HERE, "..", ".."))
CFG_PATH = os.path.join(WS, "00_ADMIN", "config.json")


def load_cfg():
    with open(CFG_PATH, encoding="utf-8") as f:
        return json.load(f)


def ws(*p):
    return os.path.join(WS, *p)


def quarters(first="2004Q1", last="2025Q4"):
    y, q = int(first[:4]), int(first[5])
    ly, lq = int(last[:4]), int(last[5])
    out = []
    while (y, q) <= (ly, lq):
        out.append(f"{y}Q{q}")
        q += 1
        if q == 5:
            y, q = y + 1, 1
    return out


def sha256(path, buf=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(buf)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def assert_not_source(path, cfg):
    """Refuse to write anywhere under the read-only source roots."""
    ap = os.path.abspath(path).replace("\\", "/").lower()
    for r in cfg["source_roots_readonly"]["search_roots"]:
        if ap.startswith(os.path.abspath(r).replace("\\", "/").lower()):
            raise RuntimeError(f"Refusing to write under read-only source root: {path}")


class RunLog:
    """Minimal execution log: start/end time, runtime, peak RSS, versions."""

    def __init__(self, name):
        self.name = name
        self.t0 = time.time()
        self.lines = []
        stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
        self.path = ws("13_LOGS", f"{name}_{stamp}.log")
        self.log(f"SCRIPT {name}")
        self.log(f"START {datetime.datetime.now().isoformat(timespec='seconds')}")
        self.log(f"PYTHON {sys.version.split()[0]} PLATFORM {platform.platform()}")
        try:
            import duckdb
            self.log(f"DUCKDB {duckdb.__version__}")
        except Exception as e:  # pragma: no cover
            self.log(f"DUCKDB unavailable: {e}")

    def log(self, msg):
        line = f"[{time.time() - self.t0:9.1f}s] {msg}" if hasattr(self, "t0") else msg
        print(line, flush=True)
        self.lines.append(line)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def close(self, status="OK"):
        try:
            import psutil
            p = psutil.Process()
            mem = p.memory_info()
            peak = getattr(mem, "peak_wset", None) or mem.rss
            self.log(f"PEAK_WORKING_SET_MB {peak / 1e6:.0f}")
        except Exception:
            pass
        self.log(f"END {datetime.datetime.now().isoformat(timespec='seconds')} RUNTIME_S {time.time() - self.t0:.1f} STATUS {status}")
