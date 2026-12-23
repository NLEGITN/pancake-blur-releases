import os, sys, time, json, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eyes
D = os.path.abspath("data"); os.makedirs(D, exist_ok=True)
eyes.init(D, print)
def note(*a):
    print("::notice::" + " ".join(str(x) for x in a), flush=True)
t = time.time(); eyes.start_setup()
while True:
    j = list(eyes.jobs.values())[0]
    if j["status"] != "running": break
    time.sleep(1)
note("setup", j["status"], j["error"], "%.0f s" % (time.time() - t), eyes.status())
if j["status"] != "done":
    print(open(os.path.join(D, "eyes", "worker.log"), errors="replace").read()); sys.exit(1)
import random
n = 48; job = {}
w = eyes.Watcher(job, "m1", n * eyes.TICK)
random.seed(1)
px = bytes(random.randrange(256) for _ in range(224 * 224 * 3))
with open(w.file(0), "wb") as f:
    for k in range(n): f.write(px[k * 300:] + px[:k * 300])
t = time.time(); w.add(0, 0); w.finish(); w.th.join(300)
note("watched", n, "pictures in %.1f s with start, error:" % (time.time() - t), w.error, "on:", eyes.ST["where"])
s = eyes.see("m1"); assert s and len(s["crash"][0]) == n, "no result"
note("see ok", {k: round(max(v[0]), 1) for k, v in s.items()})
r = eyes.like("m1", [("m1", 2, 4, True)]); note("like", max(r[0]))
assert not w.error and max(r[0]) > 0.99
