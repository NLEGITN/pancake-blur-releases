import ctypes, os, subprocess, sys, tempfile, time
from ctypes import wintypes as w
import openfolder as o
u = o._user32()
def top():
    """the first big visible window from the top"""
    out=[]; K=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def f(h,_):
        r=w.RECT(); ctypes.windll.user32.GetWindowRect(w.HWND(h),ctypes.byref(r)); t=ctypes.create_unicode_buffer(300); u.GetWindowTextW(h,t,300)
        c=ctypes.create_unicode_buffer(64); u.GetClassNameW(h,c,64)
        if u.IsWindowVisible(h) and not u.IsIconic(h) and r.right-r.left>200 and r.bottom-r.top>150 and c.value not in("Progman","WorkerW"): out.append((c.value,t.value))
        return True
    u.EnumWindows(K(f),0); return out[:4]
base=tempfile.mkdtemp(); A=os.path.join(base,"2026-12-31","09.15 - Funny videos (30 videos)"); B=os.path.join(base,"2026-12-31","10.20 - GTA6 crash 'x' & more")
os.makedirs(A); os.makedirs(B); open(os.path.join(A,"a.mp4"),"w").close()
cover=subprocess.Popen([sys.executable,"-c","import tkinter as t;r=t.Tk();r.title('EDITOR');r.geometry('1000x700+0+0');r.after(100,r.focus_force);r.mainloop()"])
def cur():
    cover_front=None
    time.sleep(1); fg=u.GetForegroundWindow(); t=ctypes.create_unicode_buffer(300); u.GetWindowTextW(fg,t,300); return "active=%r top=%r"%(t.value,top())
time.sleep(4); R=["start "+cur()]
t0=time.time(); o.show(A); R.append("A %.1fs "%(time.time()-t0)+cur()); okA=o._is(top()[0][1],A)
def raise_cover():
    K=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def f(h,_):
        t=ctypes.create_unicode_buffer(300); u.GetWindowTextW(h,t,300)
        if t.value=="EDITOR": o._front(h)
        return True
    u.EnumWindows(K(f),0)
raise_cover(); R.append("cover "+cur()); okC=top()[0][1]=="EDITOR"
n=len(o._explorers()); o.show(A); R.append("A again "+cur()+" windows %d->%d"%(n,len(o._explorers()))); okA2=o._is(top()[0][1],A) and len(o._explorers())==n
raise_cover(); o.show(B); R.append("B "+cur()); okB=o._is(top()[0][1],B)
raise_cover(); time.sleep(1); okD=top()[0][1]=="EDITOR"      # the folder isn't stuck on top
cover.kill()
print("\n".join(R)); msg="A %s, cover %s, again %s, B %s, notstuck %s | "%(okA,okC,okA2,okB,okD)+" | ".join(R)
print("::notice title=openfolder::"+msg)
sys.exit(0 if okA and okA2 and okB and okD else 1)
