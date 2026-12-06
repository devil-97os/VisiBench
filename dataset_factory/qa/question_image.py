"""Lossless task illustrations. The renderer accepts only a visual and public question."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import matplotlib
from PIL import Image, ImageDraw, ImageFont

VERSION = 1


def relative_name(sample_id):
    token = sha256(sample_id.encode("utf-8")).hexdigest()
    return f"question_images/{token}.png"


@lru_cache(maxsize=32)
def font(size):
    path = Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans.ttf"
    return ImageFont.truetype(str(path), size)


def render(source, question):
    words = question.split()
    if not words:
        raise ValueError("Question image requires non-empty text")
    with Image.open(source) as raw:
        visual = raw.convert("RGB")
    width, height = visual.size
    face = font(min(40, max(18, width // 36)))
    pad = face.size
    limit = width - 2 * pad
    lines = []
    current = ""
    for word in words:
        candidate = (current + " " + word).strip()
        if face.getlength(candidate) <= limit:
            current = candidate
            continue
        if current:
            lines.append(current)
        current = ""
        for char in word:
            if face.getlength(current + char) > limit:
                if not current:
                    raise ValueError("Question glyph exceeds available width")
                lines.append(current)
                current = ""
            current += char
    if current:
        lines.append(current)
    stride = sum(face.getmetrics()) + face.size // 4
    canvas = Image.new("RGB", (width, height + 2 * pad + stride * len(lines)), "white")
    canvas.paste(visual)
    draw = ImageDraw.Draw(canvas)
    # Black on white has a 21:1 WCAG contrast ratio. Check each ink box against
    # its own padded line slot, including ascenders, descenders and overhang.
    for i, line in enumerate(lines):
        top = height + pad + i * stride
        xy = (pad, top)
        left, y, right, bottom = draw.textbbox(xy, line, font=face, anchor="lt")
        if not (0 < left < right < width and height < top <= y < bottom <= top + stride <= canvas.height):
            raise ValueError("Question text outside its footer line")
        draw.text(xy, line, fill="black", font=face, anchor="lt")
    output = BytesIO()
    canvas.save(output, format="PNG")
    return output.getvalue()


def fields(folder, source, sample_id, question, *, write=False):
    name = relative_name(sample_id)
    path = folder / name
    expected = render(source, question)
    if write:
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as handle:
            handle.write(expected)
    elif path.resolve().parent != folder.resolve() / "question_images" or not path.is_file() or path.read_bytes() != expected:
        raise ValueError("Question image differs from its verified visual and question")
    with Image.open(path) as image:
        image.load()
    return {"question_image_path": name, "question_image_sha256": sha256(expected).hexdigest()}
