"""
Pancake Blur — the part that looks at the pictures (runs as its own small program, so if a graphics driver trips
over it only the watching stops, never the editor).

  python eyes_worker.py <lib folder or "-"> <model.onnx or "-"> <labels.json> [cpu]

Reads one JSON command per line and answers one JSON line each:
  {"watch": file, "t0": 120, "stop": 175}   raw 224x224 RGB pictures, one per tick, the first one is tick t0
  {"save": file}                            write everything watched so far (one picture = one fingerprint)
  {"sims": out, "from": file}               how much every picture looks like every sentence in labels.json
  {"like": [[file, a, b, good]...], "from": file}   how much every picture looks like the ones you marked
"""
import base64
import json
import os
import sys


def say(**k):
    sys.stdout.write(json.dumps(k) + "\n")
    sys.stdout.flush()


def load(lib, model, only_cpu):
    if lib != "-":
        sys.path.insert(0, lib)
        if os.name == "nt":
            import ctypes
            # onnxruntime needs Microsoft's C++ runtime. A PC without it uses the copy that ships with the app.
            near = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "whisper"))
            for dll in ("msvcp140.dll",):
                try:
                    ctypes.WinDLL(dll)
                except OSError:
                    try:
                        ctypes.WinDLL(os.path.join(near, dll))
                    except OSError:
                        pass
    import numpy as np
    if model == "-":                           # only comparing fingerprints
        return np, None, ""
    import onnxruntime as ort
    ort.set_default_logger_severity(4)

    def session(gpu):
        so = ort.SessionOptions()
        so.log_severity_level = 4
        so.add_free_dimension_override_by_name("n", BATCH)
        if gpu:
            so.enable_mem_pattern = False
            so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            prov = [("DmlExecutionProvider", {"performance_preference": "high_performance", "device_filter": "gpu"}), "CPUExecutionProvider"]
        else:
            so.intra_op_num_threads = max(1, min(8, (os.cpu_count() or 4) - 1))
            prov = ["CPUExecutionProvider"]
        return ort.InferenceSession(model, so, providers=prov)

    run = lambda s, a: s.run(None, {"frames": a})[0]
    if not only_cpu and "DmlExecutionProvider" in ort.get_available_providers():
        try:
            s = session(True)
            if s.get_providers()[0] == "DmlExecutionProvider":
                # some drivers answer nonsense: the card must agree with the processor on a test picture first
                y, x = np.mgrid[0:SIZE, 0:SIZE]
                one = np.stack([x, y, (x // 28 + y // 28) % 2 * 255], -1).clip(0, 255).astype(np.uint8)
                test = np.stack([np.roll(one, k * 20, 1) for k in range(BATCH)])
                g = run(s, test)
                c = run(session(False), test)
                if np.isfinite(g).all() and float((g * c).sum(1).min()) > 0.99:
                    return np, s, "graphics card"
        except Exception as e:  # noqa: BLE001
            sys.stderr.write("graphics card not used: %s\n" % str(e)[:300])
    return np, session(False), "processor"


BATCH = 8
SIZE = 224


def main():
    lib, model, labels = sys.argv[1:4]
    np, sess, where = load(lib, model, "cpu" in sys.argv[4:])
    say(ready=True, where=where)
    frame = SIZE * SIZE * 3
    got = {}                                   # tick -> fingerprint

    def read(path):
        return np.fromfile(path, np.float16).reshape(-1, 768).astype(np.float32)

    for line in sys.stdin:
        try:
            q = json.loads(line)
            if "watch" in q:
                n = 0
                with open(q["watch"], "rb") as f:
                    while True:
                        b = f.read(frame * BATCH)
                        k = len(b) // frame
                        if not k:
                            break
                        a = np.zeros((BATCH, SIZE, SIZE, 3), np.uint8)
                        a[:k] = np.frombuffer(b, np.uint8, k * frame).reshape(k, SIZE, SIZE, 3)
                        e = sess.run(None, {"frames": a})[0][:k]
                        for i in range(k):
                            got[int(q["t0"]) + n + i] = e[i].astype(np.float16)
                        n += k
                        say(step=k)
                say(done=n)
            elif "save" in q:
                out = np.zeros((max(got) + 1 if got else 0, 768), np.float16)
                for t, v in got.items():
                    out[t] = v
                out.tofile(q["save"] + ".part")
                os.replace(q["save"] + ".part", q["save"])
                got = {}
                say(saved=len(out))
            elif "sims" in q:
                with open(labels, encoding="utf-8") as f:
                    L = json.load(f)
                T = np.frombuffer(base64.b64decode(L["vectors"]), np.float16).reshape(-1, 768).astype(np.float32)
                E = read(q["from"])
                s = np.clip(np.round((E @ T.T * L["scale"] + L["bias"]) * 100), -32000, 32000).astype("<i2")
                s[~E.any(1)] = -32000           # ticks nobody watched
                s.tofile(q["sims"] + ".part")
                os.replace(q["sims"] + ".part", q["sims"])
                say(sims=len(E))
            elif "like" in q:
                E = read(q["from"])
                best = {True: np.zeros(len(E)), False: np.zeros(len(E))}
                for path, a, b, good in q["like"]:
                    X = read(path)[max(0, int(a)):int(b) + 1]
                    X = X[X.any(1)][:60]
                    if len(X):
                        best[bool(good)] = np.maximum(best[bool(good)], (E @ X.T).max(1))
                say(good=[round(float(v), 3) for v in best[True]], bad=[round(float(v), 3) for v in best[False]])
            else:
                say(error="unknown command")
        except Exception as e:  # noqa: BLE001
            say(error=str(e)[:300])


if __name__ == "__main__":
    main()
