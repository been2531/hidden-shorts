#!/usr/bin/env python3
"""Shared box load gate (stdlib only). Priority rule: CPU/memory first goes to whatever bot 중현 님 is chatting with;
background renders wait here.

OK to start a background heavy job when ALL hold:
  - 1-min loadavg < max_load            (default 0.6 * cores; env RZ_GATE_MAX_LOAD)
  - MemAvailable  > min_mem_mb          (default 2048 MB;     env RZ_GATE_MIN_MEM_MB)
  - no heavy process (ffmpeg / blender / flipcut.py / geo_template / amp.make_episode / shotlib) is running that was
    launched OUTSIDE the gate (gated jobs carry RZ_GATED=1 in their environment, inherited by their children)

CLI
  rz_loadgate.py check                                  # print reason; exit 0 ok / 1 busy
  rz_loadgate.py wait [--max-load X] [--min-mem MB] [--timeout S] [--poll S]   # exit 0 when ok, 2 on timeout
  rz_loadgate.py run [--timeout S] -- <cmd ...>         # wait, then exec cmd under nice 19 with RZ_GATED=1 (exit 2 on timeout)
Prefix example for any bot's render:  python3 /home/box/routinizer/rz_loadgate.py run --timeout 7200 -- python3 -m amp.make_episode sb.json
Python:  import rz_loadgate as g; ok, why = g.check()   |   g.wait(timeout=3600)   |   env=g.gated_env()
"""
import argparse
import os
import sys
import time

HEAVY = ("ffmpeg", "blender", "flipcut.py", "geo_template/", "amp.make_episode", "amp.run ", "shotlib")
CORES = os.cpu_count() or 1
DEF_MAX_LOAD = float(os.environ.get("RZ_GATE_MAX_LOAD", round(0.6 * CORES, 2)))
DEF_MIN_MEM = int(os.environ.get("RZ_GATE_MIN_MEM_MB", 2048))


def mem_available_mb():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0


def ungated_heavy():
    me, out = os.getpid(), []
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == me:
            continue
        try:
            cmd = open(f"/proc/{pid}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")
        except OSError:
            continue
        if not any(h in cmd for h in HEAVY) or "rz_loadgate" in cmd:
            continue
        try:
            gated = b"RZ_GATED=1" in open(f"/proc/{pid}/environ", "rb").read()
        except OSError:
            gated = False  # other user's process: treat as foreground
        if not gated:
            out.append(f"{pid}:{cmd[:70]}")
    return out


def check(max_load=None, min_mem_mb=None):
    max_load = DEF_MAX_LOAD if max_load is None else max_load
    min_mem_mb = DEF_MIN_MEM if min_mem_mb is None else min_mem_mb
    l1 = os.getloadavg()[0]
    if l1 >= max_load:
        return False, f"load {l1:.2f} >= {max_load}"
    m = mem_available_mb()
    if m <= min_mem_mb:
        return False, f"mem avail {m} MB <= {min_mem_mb}"
    h = ungated_heavy()
    if h:
        return False, f"foreground heavy job ({h[0]})"
    return True, f"ok load {l1:.2f}/{max_load} mem {m} MB"


def wait(timeout=3600, poll=30, **kw):
    end = time.time() + timeout
    while True:
        ok, why = check(**kw)
        if ok or time.time() >= end:
            return ok, why
        time.sleep(poll)


def gated_env(env=None):
    e = dict(os.environ if env is None else env)
    e["RZ_GATED"] = "1"
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("check", "wait", "run"))
    ap.add_argument("--max-load", type=float)
    ap.add_argument("--min-mem", type=int)
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--poll", type=int, default=30)
    argv = sys.argv[1:]
    cmd = argv[argv.index("--") + 1:] if "--" in argv else []
    a = ap.parse_args(argv[:argv.index("--")] if "--" in argv else argv)
    kw = dict(max_load=a.max_load, min_mem_mb=a.min_mem)
    if a.mode == "check":
        ok, why = check(**kw)
    else:
        ok, why = wait(a.timeout, a.poll, **kw)
    print(why, file=sys.stderr)
    if a.mode == "run" and ok:
        if not cmd:
            sys.exit("run: no command")
        os.execvpe("nice", ["nice", "-n", "19"] + cmd, gated_env())
    sys.exit(0 if ok else (1 if a.mode == "check" else 2))


if __name__ == "__main__":
    main()
