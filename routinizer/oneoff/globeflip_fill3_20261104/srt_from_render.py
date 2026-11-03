"""srt_from_render.py RENDER.py OUT.srt — EN SRT from the episode render's own on-screen caption chunks (CHUNKS/TL),
i.e. exactly the burned-in caption text and timing; cues merged to <=42 chars like gen_srt.py."""
import importlib.util, json, os, sys
src, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.chdir(os.path.dirname(os.path.abspath(src))); sys.argv = [src]
spec = importlib.util.spec_from_file_location("r", src); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
gap = getattr(R, "GAP", 0.3)
cues = []
for k in R.KEYS:
    cs = R.CHUNKS[k]; a, b = R.TL[k]
    st = [c[0][1] for c in cs]; en = [st[i + 1] if i + 1 < len(cs) else b + 0.12 for i in range(len(cs))]
    cur = None
    for i, c in enumerate(cs):
        txt = " ".join(x[0] for x in c)
        if cur and len(cur[2]) + 1 + len(txt) <= 42: cur = (cur[0], en[i], cur[2] + " " + txt)
        else:
            if cur: cues.append(cur)
            cur = (max(st[i], a - 0.05) if i == 0 else st[i], en[i], txt)
    cues.append(cur)
cues = [(x, min(y, cues[i + 1][0]) if i + 1 < len(cues) else y, t) for i, (x, y, t) in enumerate(cues)]
def ts(x): x = max(0, x); ms = int(round(x * 1000)); return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"
with open(out, "w") as f:
    for i, (x, y, t) in enumerate(cues, 1): f.write(f"{i}\n{ts(x)} --> {ts(y)}\n{t}\n\n")
print(out, len(cues), "cues; TOTAL", R.TOTAL, "last end", round(cues[-1][1], 2))
