"""
Pancake Blur — 👁 Watch the gameplay: looks at the picture itself, twice a second, and says what is in it.

A picture-recognition model (SigLIP 2 by Google, Apache 2.0) turns every picture into a fingerprint, and that is
compared with the sentences in eyes_labels.json ("a car flipped upside down", "a large fiery explosion"…). Everything
runs on this PC, on the graphics card when it can (DirectML), else on the processor. Nothing is uploaded.

The recognition pack (about 224 MB) is downloaded once, when you ask for it: data/eyes/pack. What was seen in a
recording is kept in data/eyes/seen, so a second scan doesn't watch it again. The model runs in eyes_worker.py.
"""
import array
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import uuid
import zipfile

import brand
import engine

TICK = 0.5                       # seconds between two pictures
SIZE = 224                       # the model looks at 224x224 pictures
VER = "s2b16-1"                  # changes when the model changes: old fingerprints are watched again
ST = {"data": None, "log": print, "where": None}
jobs = {}
lock = threading.RLock()

_PYPI = "https://files.pythonhosted.org/packages/"
WHEELS = [                       # for the Python 3.12 that ships with the app
    (_PYPI + "2d/57/8aeaf160312f7f489dea47ab61e430b5cb051f59a98ae68b7133ce8fa06a/numpy-2.3.5-cp312-cp312-win_amd64.whl",
     "86945f2ee6d10cdfd67bcb4069c1662dd711f7e2a4343db5cecec06b87cf31aa", 12782922),
    (_PYPI + "88/ea/33814eb0ec96775eda4c1d30b0d86e91d7d2cd0d84c66d3915aef0e06fa3/onnxruntime_directml-1.24.4-cp312-cp312-win_amd64.whl",
     "f2ecb68b7b7b259d2ef3112ae760149f9b5a1e7c0fbb73d539da6250a648a614", 25111930),
]
MODEL_URL = os.environ.get("PANCAKE_EYES_URL", "https://raw.githubusercontent.com/NLEGITN/pancake-blur-releases/main/eyes/")
MODEL_PARTS = ["gameplay-eyes-1.onnx.001", "gameplay-eyes-1.onnx.002"]      # GitHub keeps files under 100 MB
MODEL_SIZE = 185803762
MODEL_SHA = "238b9611fe0cbc6f8c961fcc2ad0074d74d7c0f556842d7c62daf9d51232b21f"


def init(data_dir, log=print):
    ST["data"], ST["log"] = data_dir, log
    os.makedirs(os.path.join(data_dir, "eyes", "seen"), exist_ok=True)


def _dir(*p):
    return os.path.join(ST["data"] or ".", "eyes", *p)


def _lib():
    """Folder with the runtime, "-" = this Python already has it (not on Windows), None = not there."""
    if os.path.isfile(_dir("pack", "lib", "ok")):
        return _dir("pack", "lib")
    if os.name != "nt":
        import importlib.util
        if importlib.util.find_spec("onnxruntime") and importlib.util.find_spec("numpy"):
            return "-"
    return None


def model_path():
    return os.environ.get("PANCAKE_EYES_MODEL") or _dir("pack", "gameplay-eyes-1.onnx")


def labels_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "eyes_labels.json")


_labels = []


def labels():
    if not _labels:
        with open(labels_path(), encoding="utf-8") as f:
            _labels.extend(json.load(f)["labels"])
    return _labels


def ready():
    return bool(ST["data"] and _lib() and os.path.isfile(model_path()))


def on():
    """Ready and not switched off in 🔎 Find my clips."""
    return ready() and not os.path.isfile(_dir("off"))


def switch(want):
    if want:
        if os.path.isfile(_dir("off")):
            os.remove(_dir("off"))
    else:
        with open(_dir("off"), "w") as f:
            f.write("1")


def status():
    with lock:
        act = [dict(j) for j in jobs.values() if j["status"] == "running"]
        bad = [j["error"] for j in jobs.values() if j["status"] == "error"][-1:]
    return {"ready": ready(), "on": on(), "mb": round((MODEL_SIZE + sum(w[2] for w in WHEELS)) / 1e6), "where": ST["where"], "job": act[0] if act else None,
            "error": bad[0] if bad and not act and not ready() else None}


# ---------------------------------------------------------------- getting the pack

def _get(url, dest, job, sha, base, total):
    """Download into dest (.part first). A half-finished download goes on where it stopped."""
    part = dest + ".part"
    for attempt in range(4):
        have = os.path.getsize(part) if os.path.isfile(part) else 0
        req = urllib.request.Request(url, headers=dict({"User-Agent": brand.UA}, **({"Range": "bytes=%d-" % have} if have else {})))
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if have and r.status == 206 else "wb") as f:
                have = have if r.status == 206 else 0
                while True:
                    b = r.read(1 << 18)
                    if not b:
                        break
                    f.write(b)
                    have += len(b)
                    job["progress"] = round(min(0.99, (base + have) / total), 3)
                    if job.get("cancel"):
                        raise RuntimeError("Cancelled")
        except (OSError, ValueError):
            if attempt == 3 or job.get("cancel"):
                raise
            time.sleep(2 * (attempt + 1))
            continue
        if not sha or _sha(part) == sha:
            os.replace(part, dest)
            return
        os.remove(part)                       # damaged on the way: once more from the start
    raise RuntimeError("The download arrived damaged. Try again.")


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def start_setup():
    with lock:
        for j in jobs.values():
            if j["status"] == "running":
                return dict(j)
        job = {"id": uuid.uuid4().hex[:10], "kind": "setup", "status": "running", "progress": 0.0, "error": None, "step": "Downloading"}
        jobs.clear()
        jobs[job["id"]] = job

    def run():
        try:
            os.makedirs(_dir("pack"), exist_ok=True)
            total = MODEL_SIZE + sum(w[2] for w in WHEELS)
            done = 0
            if not _lib():
                if sys.version_info[:2] != (3, 12) or os.name != "nt":
                    raise RuntimeError("This copy of the app can't use the recognition pack. Get the newest installer.")
                tmp = _dir("pack", "lib.new")
                shutil.rmtree(tmp, ignore_errors=True)
                for url, sha, size in WHEELS:
                    w = _dir("pack", url.rsplit("/", 1)[1])
                    if not os.path.isfile(w):
                        _get(url, w, job, sha, done, total)
                    done += size
                    with zipfile.ZipFile(w) as z:
                        z.extractall(tmp)
                with open(os.path.join(tmp, "ok"), "w") as f:
                    f.write("1")
                shutil.rmtree(_dir("pack", "lib"), ignore_errors=True)
                os.replace(tmp, _dir("pack", "lib"))
                for url, _s, _n in WHEELS:
                    os.remove(_dir("pack", url.rsplit("/", 1)[1]))
            else:
                done = sum(w[2] for w in WHEELS)
            mp = model_path()
            if not os.path.isfile(mp):
                parts = []
                for name in MODEL_PARTS:
                    p = _dir("pack", name)
                    if not os.path.isfile(p):
                        _get(MODEL_URL + name, p, job, None, done, total)
                    done += os.path.getsize(p)
                    parts.append(p)
                job["step"] = "Checking"
                with open(mp + ".part", "wb") as out:
                    for p in parts:
                        with open(p, "rb") as f:
                            shutil.copyfileobj(f, out, 1 << 20)
                ok = _sha(mp + ".part") == MODEL_SHA
                for p in parts:
                    os.remove(p)
                if not ok:
                    os.remove(mp + ".part")
                    raise RuntimeError("The download arrived damaged. Try again.")
                os.replace(mp + ".part", mp)
            job["step"] = "Checking"
            w = Worker()                       # really start it once: better to find out now than in a scan
            w.close()
            job["status"], job["progress"] = "done", 1.0
            ST["log"]("👁 recognition pack ready, runs on the", ST["where"])
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            job["status"] = "error"
            job["error"] = "Stopped." if job.get("cancel") else "Couldn't get the recognition pack: %s" % e
    threading.Thread(target=run, daemon=True).start()
    return dict(job)


def cancel_setup():
    with lock:
        for j in jobs.values():
            j["cancel"] = True


# ---------------------------------------------------------------- the little program that looks

class Worker:
    def __init__(self, model=True):
        exe = sys.executable
        if os.name == "nt" and os.path.basename(exe).lower() == "pythonw.exe":
            p = os.path.join(os.path.dirname(exe), "python.exe")
            exe = p if os.path.isfile(p) else exe
        cmd = [exe, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "eyes_worker.py"), _lib() or "-", model_path() if model else "-", labels_path()]
        if os.environ.get("PANCAKE_EYES_CPU"):
            cmd.append("cpu")
        self.err = open(_dir("worker.log"), "wb")
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, creationflags=engine.NO_WINDOW)
        a = self._read()
        if not a.get("ready"):
            self.close()
            raise RuntimeError(a.get("error") or "The picture recognition couldn't start on this PC.")
        if model:
            ST["where"] = a["where"]

    def _read(self):
        while True:
            line = self.p.stdout.readline()
            if not line:
                self.close()
                raise RuntimeError("The picture recognition stopped by itself (details in data/eyes/worker.log).")
            try:
                return json.loads(line)
            except ValueError:
                continue                       # something a driver printed

    def ask(self, on_step=None, **q):
        self.p.stdin.write((json.dumps(q) + "\n").encode())
        self.p.stdin.flush()
        while True:
            a = self._read()
            if "step" in a:
                if on_step:
                    on_step(a["step"])
                continue
            if a.get("error"):
                raise RuntimeError(a["error"])
            return a

    def close(self):
        try:
            self.p.kill()
            self.p.wait(10)
        except Exception:  # noqa: BLE001
            pass
        self.err.close()


def seen_file(mid, ext="fp"):
    return _dir("seen", "%s.%s.%s" % (re.sub(r"[^\w]", "", str(mid))[:40], VER, ext))


def has_seen(mid):
    return bool(mid) and os.path.isfile(seen_file(mid))


class Watcher:
    """Looks at pieces of one recording while FFmpeg is still reading the others."""
    def __init__(self, job, mid, dur):
        self.job, self.mid, self.n = job, mid, max(1, int(dur / TICK))
        self.dir = _dir("tmp-" + uuid.uuid4().hex[:8])
        os.makedirs(self.dir, exist_ok=True)
        self.cv = threading.Condition()
        self.todo, self.closed, self.error, self.looked = [], False, None, 0
        self.th = threading.Thread(target=self._run, daemon=True)
        self.th.start()

    def file(self, k):
        return os.path.join(self.dir, "%d.rgb" % k)

    def add(self, k, t0):
        with self.cv:
            self.todo.append((self.file(k), t0))
            self.cv.notify()

    @property
    def progress(self):
        return min(1.0, self.looked / self.n)

    def _step(self, k):
        self.looked += k
        if self.job.get("_cancel"):
            raise RuntimeError("Cancelled")

    def _run(self):
        w = None
        try:
            w = Worker()
            while True:
                with self.cv:
                    while not self.todo and not self.closed:
                        self.cv.wait(0.5)
                        if self.job.get("_cancel"):
                            return
                    if not self.todo:
                        break
                    path, t0 = self.todo.pop(0)
                w.ask(self._step, watch=path, t0=t0)
                os.remove(path)
            w.ask(save=seen_file(self.mid))
        except Exception as e:  # noqa: BLE001
            self.error = str(e)
            if not self.job.get("_cancel"):
                traceback.print_exc()
        finally:
            if w:
                w.close()
            shutil.rmtree(self.dir, ignore_errors=True)

    def finish(self):
        with self.cv:
            self.closed = True
            self.cv.notify()


# ---------------------------------------------------------------- what the pictures mean

FLOOR = -3.0                     # a sentence that fits less than this isn't there, however ordinary the rest looks
_seen = {}


def _sims(mid):
    """[tick][label] = how well the sentence fits (hundredths), from the kept fingerprints."""
    fp, out = seen_file(mid), seen_file(mid, "sims-" + _sha(labels_path())[:8])
    n = len(labels())
    if not os.path.isfile(out):
        w = Worker(model=False)
        try:
            w.ask(sims=out, **{"from": fp})
        finally:
            w.close()
    a = array.array("h")
    with open(out, "rb") as f:
        a.frombytes(f.read())
    if sys.byteorder == "big":
        a.byteswap()
    return [a[i:i + n] for i in range(0, len(a), n)]


def see(mid):
    """What is in the picture, per tick: {kind: ([how sure], [which sentence])}. Over 0 = it is there, 2 and up = no doubt.
    None when this recording hasn't been watched.

    A sentence only counts for as much as it fits better than the best "ordinary gameplay" sentence, less its own bar
    (how high it gets on ordinary gameplay by mistake). One picture on its own counts for less than two in a row."""
    if not has_seen(mid):
        return None
    key = (mid, os.path.getmtime(seen_file(mid)))
    if key in _seen:
        return _seen[key]
    L, S = labels(), _sims(mid)
    plain = [i for i, x in enumerate(L) if x["kind"] == "-"]
    base = [max(max(r[i] for i in plain) / 100.0, FLOOR) if r[0] > -32000 else None for r in S]
    out = {}
    for i, x in enumerate(L):
        if x["kind"] == "-":
            continue
        v, w = out.setdefault(x["kind"], ([-9.0] * len(S), [i] * len(S)))
        bar, prev = x.get("bar", 0.0), None
        for t, r in enumerate(S):
            if base[t] is None:
                prev = None
                continue
            m = r[i] / 100.0 - base[t]
            q = (m - 1.5 if prev is None else max((m + prev) / 2, m - 1.5)) - bar
            prev = m
            if q > v[t]:
                v[t], w[t] = q, i
    _seen.clear()
    _seen[key] = out
    return out


def like(mid, examples):
    """How much each tick looks like moments you marked: (good, bad), 0..1 each. examples: [(mediaId, s, e, good)]."""
    ex = [[seen_file(m), s / TICK, e / TICK, bool(g)] for m, s, e, g in examples if has_seen(m)]
    if not any(x[3] for x in ex):
        return None
    w = Worker(model=False)
    try:
        a = w.ask(like=ex, **{"from": seen_file(mid)})
    finally:
        w.close()
    return a["good"], a["bad"]
