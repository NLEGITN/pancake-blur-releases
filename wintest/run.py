import os, sys, time, glob, zipfile, subprocess, json, traceback
R = os.path.abspath("wt"); os.makedirs(R, exist_ok=True)
z = glob.glob("7.18.0/*update*.zip") or glob.glob("7.18.0/*.zip")
print(z); zipfile.ZipFile(z[0]).extractall(R)
APP = next(os.path.dirname(p) for p in glob.glob(R + "/**/autocut.py", recursive=True))
sys.path.insert(0, APP)
def note(*a): print("::notice::" + " ".join(str(x) for x in a).replace("\n", " ")[:900], flush=True)
try:
    ff = glob.glob("ff/**/ffmpeg.exe", recursive=True)[0]
    os.environ["PANCAKE_FFMPEG"] = os.path.abspath(ff); os.environ["PANCAKE_FFPROBE"] = os.path.abspath(ff).replace("ffmpeg.exe", "ffprobe.exe")
    import engine, eyes, ears, jokes, captions, localai, translate, autocut, learn
    D = os.path.join(R, "data"); os.makedirs(D, exist_ok=True)
    for m in (eyes, captions, localai, jokes): m.init(D, print)
    autocut.SAVE_DIR = os.path.join(D, "autocut")
    t = time.time(); eyes.start_setup(); j = translate.start_setup("base.en")
    while any(x["status"] == "running" for x in list(eyes.jobs.values()) + list(translate.jobs.values())): time.sleep(1)
    note("downloads", "%.0f s" % (time.time() - t), "eyes:", [(x["status"], x["error"]) for x in eyes.jobs.values()], "said:", j["status"], j["error"], eyes.status(), "jokes", jokes.ready(), "ears", ears.ready())
    say = ["Turn left at the next street.", "Why does your stuff taste like baby powder, you absolute clown?", "The bank is over there.", "Oh my god, oh my god, help me, there is a shark, we are going to die!", "I will park the car."]
    ps = "Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;$s.SetOutputToWaveFile('%s\\v.wav');" % R
    for x in say: ps += "$p=New-Object System.Speech.Synthesis.PromptBuilder;$p.AppendText('%s');$p.AppendBreak([TimeSpan]::FromSeconds(9));$s.Speak($p);" % x
    subprocess.run(["powershell", "-Command", ps + "$s.Dispose()"], check=True)
    v = os.path.join(R, "talk.mp4")
    subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30", "-i", os.path.join(R, "v.wav"), "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", v], check=True)
    m = {"id": "t1", "name": "talk.mp4", "path": v, "probe": engine.probe(v)}
    t = time.time(); job = autocut.start_many([(m, v)], {"types": ["interesting", "funny", "scary"], "count": 3, "length": "short", "voice": True}, captions)
    jid = job if isinstance(job, str) else job["id"]
    steps = []
    while True:
        s = autocut.get(jid)
        if not steps or steps[-1] != s.get("step"): steps.append(s.get("step"))
        if s["status"] != "running": break
        time.sleep(.3)
    r = s.get("result") or {}
    note("scan", s["status"], s.get("error"), "%.0f s of %.0f s video" % (time.time() - t, m["probe"]["duration"]), steps, r.get("voiceNote"))
    for x in r.get("moments", []): note(x["type"], x["start"], x["end"], x["what"], x.get("lines"), "unsure" if x.get("unsure") else "")
    note("heard", ears.has_heard("t1"), "seen", eyes.has_seen("t1"), "on", eyes.ST["where"], "lines read", [f for f in os.listdir(os.path.join(D, "jokes"))])
    localai.stop()
    assert r.get("moments") and ears.has_heard("t1") and any(x.get("lines") for x in r["moments"])
except Exception as e:
    traceback.print_exc(); note("FAILED", repr(e)[:600]); os._exit(1)
os._exit(0)
