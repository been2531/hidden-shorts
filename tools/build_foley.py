"""Build the CC0 / public-domain foley library used by overlay_qc.foley.

Sources (no API key; licences recorded in assets/audio/cc0/LICENSES.json):
  Kenney "Impact Sounds" + "Interface Sounds" (CC0)  -> assets/audio/cc0/kenney/*.ogg (as shipped)
  Wikimedia Commons public-domain recordings          -> trimmed seamless beds (assets/audio/cc0/beds/*.flac)

  python3 tools/build_foley.py /path/to/commons_src
The steadiest window of each long recording is cut and cross-faded into a loop."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "audio" / "cc0"
SR = 48000
COMMONS = {
    # bed name: (file, seconds)
    "gurgle": ("Pouring_water_bottles.ogg", 6.0),
    "flow": ("Water_flowing_pouring_trickling.ogg", 8.0),
    "faucet": ("Faucet_water_into_sink.ogg", 8.0),
    "whistle": ("Air_duster.ogg", 6.0),
    "hiss": ("Can_of_compressed_air.ogg", 4.0),
    "room": ("Cooker_hood.ogg", 8.0),
    "hydraulic": ("Hydraulic_lift_down.ogg", 6.0),
    "static": ("Static_B.wav", 2.0),
    "scan": ("Alien_technology_scanning_device.ogg", 1.8),
}
URL = "https://commons.wikimedia.org/wiki/File:"


def load(p: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def steadiest(x: np.ndarray, sec: float) -> np.ndarray:
    n = int(sec * SR)
    if len(x) <= n:
        return x
    hop = SR // 10
    fr = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-12) for i in range(0, len(x) - hop, hop)])
    db = 20 * np.log10(fr)
    k = n // hop
    best, bi = -1e9, 0
    for i in range(0, len(db) - k):
        w = db[i:i + k]
        sc = np.median(w) - 1.5 * np.std(w)
        if sc > best:
            best, bi = sc, i
    return x[bi * hop: bi * hop + n]


def loopify(x: np.ndarray, xf_s=0.25) -> np.ndarray:
    m = int(xf_s * SR)
    if len(x) < 3 * m:
        return x
    a = np.linspace(0, 1, m)
    y = x[:-m].copy()
    y[:m] = x[-m:] * (1 - a) + x[:m] * a
    return y


def main(src: Path):
    (OUT / "beds").mkdir(parents=True, exist_ok=True)
    lic = {"kenney": {"license": "CC0 1.0", "author": "Kenney (www.kenney.nl)", "packs": ["Impact Sounds 1.0", "Interface Sounds 1.0"],
                      "url": "https://kenney.nl/assets/impact-sounds , https://kenney.nl/assets/interface-sounds"}, "beds": {}}
    for name, (f, sec) in COMMONS.items():
        x = steadiest(load(src / f), sec + 0.25)
        x = loopify(x)
        x = x / (np.abs(x).max() or 1) * 0.89
        tmp = OUT / "beds" / f"{name}.wav"
        pcm = (x * 32767).astype("<i2")
        import wave
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), str(tmp.with_suffix(".flac"))], check=True)
        tmp.unlink()
        lic["beds"][name] = {"source": URL + f, "license": "Public domain (Wikimedia Commons)", "seconds": round(len(x) / SR, 2)}
    (OUT / "LICENSES.json").write_text(json.dumps(lic, indent=1))
    print(json.dumps(lic, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else OUT / "src"))
