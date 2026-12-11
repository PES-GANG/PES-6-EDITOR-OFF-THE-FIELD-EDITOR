"""Optional: PES Master's PES 6 kit mapping, taken from their web converter on the user's own computer.

Nothing of PES Master is shipped with PES 6 Stealer. When the user asks for it (Steal kits > Get PES Master
mapping), the Stealer downloads the converter page from pesmaster.com (or reads a copy of its script that
the user saved), extracts the "PES 6" UV table and the overlay/finish images, and keeps them in the user's
settings folder. The conversion then works like the web converter:

  - the table has one line per vertex, "x y u v": x, y = place in the PES 6 texture (0..1, y up),
    u, v = place in the PES 2021 texture (0..1, v up); every 3 lines are a triangle;
  - empty pixels are filled from their neighbours (10 passes), the rest gets the shirt colour sampled
    at (0.641, 0.89) of the PES 2021 texture;
  - overlay_pes6.png is multiplied over it and finish_pes6.png drawn on top.
"""

import json
import os
import re
import time
import urllib.request

import numpy as np
from PIL import Image

PAGE = "https://www.pesmaster.com/kit-creator/converter/"
GAME = "PES 6"
FILES = ("uvs_pes6.txt", "overlay_pes6.png", "finish_pes6.png")


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (PES 6 Stealer)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def extract(js, game=GAME):
    """(uv table text, overlay path, finish path) of a game in the converter's script."""
    m = re.search(r'name:"%s",gameName:' % re.escape(game), js)
    if not m:
        raise ValueError("no \"%s\" entry in the converter's script" % game)
    end = js.find("gameName:", m.end())
    obj = js[m.start():end if end > 0 else m.start() + 4000]
    u = re.search(r"uvs:([\w$]+)", obj)
    if not u:
        raise ValueError("the \"%s\" entry has no UV table" % game)
    var = u.group(1)
    d = re.search(r"(?<![\w$.])%s=`" % re.escape(var), js)
    if not d:
        raise ValueError("UV table %s not found" % var)
    s = d.end()
    e = js.index("`", s)
    ov = re.search(r'overlay:"([^"]+)"', obj)
    fi = re.search(r'finish:"([^"]+)"', obj)
    return js[s:e], ov.group(1) if ov else None, fi.group(1) if fi else None


def parse(text):
    """UV table text -> float array (vertices, 4); the length is a multiple of 3."""
    rows = []
    for line in re.split(r"(?:\\r)?\r?\n|\\r\\n", text.strip()):
        p = line.replace("\\r", "").split()
        if len(p) == 4:
            rows.append([float(x) for x in p])
    a = np.array(rows, dtype=np.float64)
    n = len(a) - len(a) % 3
    if n < 3:
        raise ValueError("the UV table is empty")
    return a[:n]


def folder(settings_dir):
    return os.path.join(settings_dir, "pesmaster")


def available(settings_dir):
    return os.path.isfile(os.path.join(folder(settings_dir), FILES[0]))


def info(settings_dir):
    try:
        with open(os.path.join(folder(settings_dir), "source.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(settings_dir, table, images, source):
    d = folder(settings_dir)
    os.makedirs(d, exist_ok=True)
    parse(table)  # check it
    with open(os.path.join(d, FILES[0]), "w", encoding="utf-8", newline="\n") as f:
        f.write(table)
    for name, data in images.items():
        with open(os.path.join(d, name), "wb") as f:
            f.write(data)
    with open(os.path.join(d, "source.json"), "w", encoding="utf-8") as f:
        json.dump({"source": source, "date": time.strftime("%Y-%m-%d %H:%M"),
                   "images": sorted(images)}, f)


def download(settings_dir, page=PAGE):
    """Downloads the mapping from pesmaster.com into the settings folder. Returns a short report."""
    html = _get(page).decode("utf-8", errors="replace")
    m = re.search(r'["\']([^"\']*dist/index\.[\w]+\.js)["\']', html)
    if not m:
        raise ValueError("the converter page has no script")
    js_url = urllib.request.urljoin(page, m.group(1))
    js = _get(js_url).decode("utf-8", errors="replace")
    table, ov, fi = extract(js)
    images = {}
    for rel, name in ((ov, FILES[1]), (fi, FILES[2])):
        if rel:
            try:
                images[name] = _get(urllib.request.urljoin(page, rel))
            except OSError:
                pass
    _save(settings_dir, table, images, js_url)
    return "%d triangles, %s" % (len(parse(table)) // 3, ", ".join(sorted(images)) or "no overlay images")


def load_file(settings_dir, path):
    """Takes the mapping from a copy of the converter's script (index.*.js) or a UV table text file."""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    images = {}
    if "gameName:" in text:
        table, ov, fi = extract(text)
        base = os.path.dirname(path)
        for rel, name in ((ov, FILES[1]), (fi, FILES[2])):
            for cand in (os.path.join(base, os.path.basename(rel or "")), os.path.join(base, name)):
                if rel and os.path.isfile(cand):
                    with open(cand, "rb") as fh:
                        images[name] = fh.read()
                    break
    else:
        table = text
    _save(settings_dir, table, images, os.path.abspath(path))
    return "%d triangles, %s" % (len(parse(table)) // 3, ", ".join(sorted(images)) or "no overlay images")


# ---------------------------------------------------------------- conversion

def _sample(src, x, y):
    h, w = src.shape[:2]
    x = np.clip(x - 0.5, 0, w - 1.001)
    y = np.clip(y - 0.5, 0, h - 1.001)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    a = src[y0, x0] * (1 - fx) + src[y0, x0 + 1] * fx
    b = src[y0 + 1, x0] * (1 - fx) + src[y0 + 1, x0 + 1] * fx
    return a * (1 - fy) + b * fy


def _raster(table, src, W, H):
    """Draws the triangles: returns (rgb float array H x W x 3, filled mask)."""
    hs, ws = src.shape[:2]
    out = np.zeros((H, W, 3), dtype=np.float32)
    mask = np.zeros((H, W), dtype=bool)
    P = np.empty((len(table), 2))
    P[:, 0] = table[:, 0] * W
    P[:, 1] = (1 - table[:, 1]) * H
    S = np.empty((len(table), 2))
    S[:, 0] = table[:, 2] * ws
    S[:, 1] = (1 - table[:, 3]) * hs
    for i in range(0, len(table), 3):
        X, U = P[i:i + 3], S[i:i + 3]
        m = np.array([[X[1, 0] - X[0, 0], X[2, 0] - X[0, 0]], [X[1, 1] - X[0, 1], X[2, 1] - X[0, 1]]])
        det = m[0, 0] * m[1, 1] - m[0, 1] * m[1, 0]
        if abs(det) < 1e-9:
            continue
        x0, y0 = np.floor(X.min(axis=0)).astype(int)
        x1, y1 = np.ceil(X.max(axis=0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W - 1), min(y1, H - 1)
        if x1 < x0 or y1 < y0:
            continue
        inv = np.array([[m[1, 1], -m[0, 1]], [-m[1, 0], m[0, 0]]]) / det
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        dx, dy = xs - X[0, 0], ys - X[0, 1]
        l1 = inv[0, 0] * dx + inv[0, 1] * dy
        l2 = inv[1, 0] * dx + inv[1, 1] * dy
        inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l1 + l2 <= 1 + 1e-6)
        if not inside.any():
            continue
        u = U[0, 0] + l1 * (U[1, 0] - U[0, 0]) + l2 * (U[2, 0] - U[0, 0])
        v = U[0, 1] + l1 * (U[1, 1] - U[0, 1]) + l2 * (U[2, 1] - U[0, 1])
        col = _sample(src, u[inside], v[inside])
        reg = out[y0:y1 + 1, x0:x1 + 1]
        reg[inside] = col
        mask[y0:y1 + 1, x0:x1 + 1] |= inside
    return out, mask


def _dilate(img, mask, passes=10):
    """Fills empty pixels with the average of their filled neighbours, like the web converter."""
    for _ in range(passes):
        if mask.all():
            break
        acc = np.zeros_like(img)
        cnt = np.zeros(mask.shape, dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            m = np.roll(mask, (dy, dx), axis=(0, 1))
            c = np.roll(img, (dy, dx), axis=(0, 1))
            if dy == 1:
                m[0, :] = False
            elif dy == -1:
                m[-1, :] = False
            if dx == 1:
                m[:, 0] = False
            elif dx == -1:
                m[:, -1] = False
            acc += c * m[..., None]
            cnt += m
        new = (~mask) & (cnt > 0)
        img[new] = np.round(acc[new] / cnt[new][:, None])
        mask = mask | new
    return img, mask


def convert(src_img, settings_dir, size=1024):
    """A PES 2021 kit texture -> PES 6 all.png (size x size) with PES Master's mapping."""
    d = folder(settings_dir)
    with open(os.path.join(d, FILES[0]), encoding="utf-8") as f:
        table = parse(f.read())
    im = src_img.convert("RGB")
    src = np.asarray(im, dtype=np.float32)
    img, mask = _raster(table, src, size, size)
    img, mask = _dilate(img, mask)
    # background: the colour at (0.641, 0.89) of the PES 2021 texture
    w, h = im.size
    x, y, s = int(w * 0.641), int(h * (1 - 0.11)), max(1, int(w * 0.003))
    bg = np.asarray(im.crop((x, y, x + s, y + s)), dtype=np.float32).reshape(-1, 3).mean(axis=0)
    img[~mask] = bg
    ov = os.path.join(d, FILES[1])
    if os.path.isfile(ov):
        o = np.asarray(Image.open(ov).convert("RGB").resize((size, size), Image.BILINEAR), dtype=np.float32)
        img = img * o / 255.0
    out = Image.fromarray(np.clip(img + 0.5, 0, 255).astype(np.uint8), "RGB")
    fi = os.path.join(d, FILES[2])
    if os.path.isfile(fi):
        f = Image.open(fi).convert("RGBA").resize((size, size), Image.BILINEAR)
        out = Image.alpha_composite(out.convert("RGBA"), f).convert("RGB")
    return out
