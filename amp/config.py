import os
from pathlib import Path
W, H, FPS = 1080, 1920, 30
SUPERTONIC_PY = "/workspace/venv-supertonic/bin/python"
WHISPER_PY = "/workspace/venv-whisper/bin/python"
WHISPER_MODEL = "small.en"
FONT_TITLE = os.environ.get("HS_FONT_TITLE") or str(Path.home() / ".fonts" / "Pretendard-ExtraBold.otf")
FONT_BODY = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
CAPTION_FONT_NAME = "Noto Sans CJK KR"
NICE = ["nice", "-n", "19"]
FFMPEG_THREADS = "2"  # Shorts Manager has CPU priority on the shared box
ROOT = Path(__file__).resolve().parent.parent
