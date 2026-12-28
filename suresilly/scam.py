"""A scam-alert Reel from the ready-made stock. No AI here: words, screens and art were all made and approved in advance."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import PACKAGE, POSTS
from .render import RenderError

STOCK = PACKAGE / "stock"
STILLS = (1.5, 7.9, 9.9, 11.8, 15.9, 19.0)  # the opening line, the three signs, the rule, the ending


def left() -> list[dict]:
    """Reels you haven't been shown yet. The scam that has rested longest comes first."""
    seen: dict[str, str] = {}  # stock id -> scam, oldest first
    for path in sorted(POSTS.glob("*/post.json")):
        post = json.loads(path.read_text())
        if "stock" in post and any((path.parent / name).exists() for name in ("review_delivery.json", "published.json")):
            seen[post["stock"]] = post["scam"]
    order = list(seen.values())
    rested = {scam: order[::-1].index(scam) for scam in order}
    fresh = [item for item in json.loads((STOCK / "stock.json").read_text()) if item["id"] not in seen]
    return sorted(fresh, key=lambda item: -rested.get(item["scam"], len(order)))


def write() -> dict:
    """The next Reel's post: its words, caption and alt text, all from the stock."""
    item, *rest = left()
    facts = json.loads((STOCK / "facts.json").read_text())[item["scam"]]
    rule = " ".join(facts["rule"].split())
    signs = [sign["label"] for sign in item["signs"]]
    texts = [item["hook"], *(f"Sign {n}: {sign}" for n, sign in enumerate(signs, 1)), rule, " ".join(facts["close"].split())]
    caption = "\n".join([
        f"“{item['hook']}”", "", f"This is the {facts['name']} scam. 3 signs it’s fake:", *(f"{n}. {sign}" for n, sign in enumerate(signs, 1)),
        "", rule, "Already paid? Call 1930, India’s cyber crime helpline, right away.",
        "", facts["send"], "", f"{facts['source']}. The message in the video is our example.", "", facts["tags"]])
    alt = (f"A video about the {facts['name']} scam. An example text on a phone says: {' '.join(item['messages'])} "
           f"Three signs it’s fake: {'; '.join(signs)}. {rule}")
    return {"format": "scam", "topic": facts["name"], "stock": item["id"], "scam": item["scam"], "stock_left": len(rest),
            "slides": [{"text": text} for text in texts], "caption": caption, "alt": alt[:1000]}


def make(post: dict, post_dir: Path) -> None:
    """Write reel.mp4, one picture per moment for the preview, and the contact sheet."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("ffmpeg is not installed, so the Reel could not be made.")
    video, slides = post_dir.resolve() / "reel.mp4", post_dir.resolve() / "slides"
    slides.mkdir(parents=True, exist_ok=True)

    def do(*command: str) -> None:
        done = subprocess.run(command, capture_output=True, text=True, cwd=STOCK)
        if done.returncode != 0:
            raise RenderError(f"The Reel could not be made: {done.stderr.strip()[-300:]}")

    do(sys.executable, "build.py", post["stock"], str(video))
    for number, second in enumerate(STILLS, 1):
        do(ffmpeg, "-y", "-loglevel", "error", "-ss", str(second), "-i", str(video), "-frames:v", "1", "-q:v", "2",
           str(slides / f"{number:02d}.jpg"))
    if len(list(slides.glob("*.jpg"))) != len(STILLS):
        raise RenderError("The Reel came out shorter than it should be.")
    do(ffmpeg, "-y", "-loglevel", "error", "-i", str(slides / "%02d.jpg"), "-vf", "scale=360:-1,tile=3x2:padding=16:margin=16:color=white",
       "-frames:v", "1", "-update", "1", str(post_dir.resolve() / "contact_sheet.png"))
    post["reel"] = {"seconds": 19.7}
