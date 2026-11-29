"""Render the recorded PTY text using its original event times. Optional Pillow."""
import json
import subprocess
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[1]
header, *events = [json.loads(line) for line in (root/"evidence/terminal.cast").read_text().splitlines()]
font_path = subprocess.check_output(["fc-match", "monospace", "-f", "%{file}"], text=True)
font = ImageFont.truetype(font_path, 14)
height = 24
width = header["width"]
line_height = 20
frames = []
durations = []
transcript = ""
for idx, (at, _, data) in enumerate(events):
    transcript += data
    duration = int(1000*(events[idx+1][0]-at)) if idx+1 < len(events) else 1500
    if duration < 40:
        continue
    frame = Image.new("RGB", (int(font.getlength(" ")*width)+36, height*line_height+32), "#171a18")
    canvas = ImageDraw.Draw(frame)
    lines = []
    for line in transcript.replace("\r", "").split("\n"):
        lines.extend(textwrap.wrap(line, width, replace_whitespace=False, drop_whitespace=False) or [""])
    for row, line in enumerate(lines[-height:]):
        color = "#badea5" if line.startswith(("trial $", "QUARANTINE", "Session q-")) else "#ecece4"
        canvas.text((16, 12+row*line_height), line, font=font, fill=color)
    frames.append(frame)
    durations.append(duration)
frames[0].save(root/"evidence/terminal.gif", save_all=True, append_images=frames[1:],
               duration=durations, loop=0, optimize=True)
