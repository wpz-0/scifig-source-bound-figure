# -*- coding: utf-8 -*-
"""Restyle an existing SVG without touching its content.

    python3 scifig_build.py restyle --svg FIG.svg --out DIR [--preset nature] [--width-mm 183]
                                    [--font-scale 1.2] [--font "Arial"] [--palette okabe-ito]
                                    [--transparent] [--title "..."]

The source figure may come from any tool (matplotlib, Illustrator, Inkscape, a
journal template).  Only presentation is edited: fonts, line widths, colours,
canvas size, background.  Every text string and every path / position is
compared before and after, so a restyle can never change what the figure says.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile

from xml.etree import ElementTree as ET

import scifig_common as C

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
TEXT_TAGS = {"text", "tspan", "textPath", "flowRoot", "flowDiv", "flowPara", "flowSpan"}
GEOM_ATTRS = ("d", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry",
              "width", "height", "points", "transform", "viewBox", "dx", "dy", "rotate",
              "textLength", "lengthAdjust", "startOffset", "xlink:href", "href")
PALETTES = {
    "okabe-ito": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442"],
    "nature": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"],
    "muted": ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"],
}


def _tag(el):
    return el.tag.split("}")[-1] if isinstance(el.tag, str) else ""


def _style_dict(el):
    s = el.get("style")
    out = {}
    if s:
        for part in s.split(";"):
            if ":" in part:
                k, v = part.split(":", 1)
                out[k.strip().lower()] = v.strip()
    return out


def get_prop(el, name):
    st = _style_dict(el)
    if name in st:
        return st[name]
    return el.get(name)


def set_prop(el, name, value):
    """Set a presentation property where the element already defines it."""
    st = _style_dict(el)
    if name in st or (el.get("style") and not el.get(name)):
        st[name] = str(value)
        el.set("style", "; ".join("%s:%s" % kv for kv in st.items()))
    else:
        el.set(name, str(value))


def _to_hex(color):
    if not color:
        return None
    c = color.strip().lower()
    named = {"white": "#ffffff", "black": "#000000", "none": None, "transparent": None}
    if c in named:
        return named[c]
    m = re.match(r"^#([0-9a-f]{3})$", c)
    if m:
        return "#" + "".join(ch * 2 for ch in m.group(1))
    if re.match(r"^#[0-9a-f]{6}$", c):
        return c
    m = re.match(r"^rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", c)
    if m:
        return "#%02x%02x%02x" % tuple(int(v) for v in m.groups())
    return None


def _is_grey(h):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return max(r, g, b) - min(r, g, b) <= 12


def _signature(root):
    """Content signature: every text string and every geometry attribute, in document order."""
    texts, geom = [], []
    for el in root.iter():
        if el is root:
            continue
        t = _tag(el)
        if t in TEXT_TAGS:
            if t == "text" or (el.text or "").strip():
                texts.append((el.text or "", el.get("x"), el.get("y"), el.get("transform")))
        if t in ("text", "metadata", "title", "desc"):
            continue
        row = [t]
        for a in GEOM_ATTRS:
            v = el.get(a)
            if v is not None:
                row.append("%s=%s" % (a, re.sub(r"\s+", " ", v.strip())))
        if len(row) > 1:
            geom.append("|".join(row))
    return texts, geom


def _viewbox(root):
    vb = root.get("viewBox")
    if vb:
        v = [float(x) for x in re.split(r"[ ,]+", vb.strip())]
        if len(v) == 4 and v[2] > 0 and v[3] > 0:
            return v
    return None


def _length(v, total_px):
    if v is None:
        return None
    m = re.match(r"^\s*(-?[\d.]+)\s*(px|pt|mm|cm|in|%)?", v)
    if not m:
        return None
    n, unit = float(m.group(1)), m.group(2) or "px"
    return {"px": n, "pt": n * 96 / 72.0, "mm": n * 96 / 25.4, "cm": n * 96 / 2.54,
            "in": n * 96.0, "%": total_px * n / 100.0}[unit]


def _font_size(el, inherited):
    st = _style_dict(el)
    if "font" in st:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(px|pt)\s", st["font"])
        if m:
            return float(m.group(1)) * (96 / 72.0 if m.group(2) == "pt" else 1.0)
    v = st.get("font-size") or el.get("font-size")
    if v:
        n = _length(v, 0)
        if n:
            return n
    return inherited


def _set_font_size(el, px):
    st = _style_dict(el)
    if "font" in st:
        m = re.match(r"^\s*((?:italic|oblique|bold|normal)\s+)*([\d.]+)\s*(?:px|pt)\s+(.*)$", st["font"])
        flags = (m.group(1).split() if m else []) or []
        del st["font"]
        for f in flags:
            st["font-weight" if f == "bold" else "font-style"] = f
        st["font-size"] = "%.2fpx" % px
        if m:
            st["font-family"] = m.group(3).strip()
        el.set("style", "; ".join("%s:%s" % kv for kv in st.items()))
    else:
        set_prop(el, "font-size", "%.2fpx" % px)


def _set_font_family(el, family):
    for e in [el] + list(el.iter()):
        st = _style_dict(e)
        if "font-family" in st or "font" in st:
            if "font" in st:
                st["font"] = re.sub(r"([\d.]+\s*(?:px|pt)\s+).*$", r"\1%s" % family, st["font"])
            else:
                st["font-family"] = family
            e.set("style", "; ".join("%s:%s" % kv for kv in st.items()))
        elif e.get("font-family"):
            e.set("font-family", family)
    if not get_prop(el, "font-family"):
        set_prop(el, "font-family", family)


def restyle(svg_in, out_dir, preset="default", width_mm=None, font_family=None, font_scale=1.0,
            stroke_scale=1.0, palette=None, transparent=False, title=None, dpi=600,
            styles=None, figure_id=None):
    os.makedirs(out_dir, exist_ok=True)
    with open(svg_in, "r", encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    for m in re.finditer(r'xmlns:([\w\-]+)="([^"]+)"', raw):
        ET.register_namespace(m.group(1), m.group(2))
    ET.register_namespace("", SVG_NS)
    try:
        root = ET.fromstring(raw.encode("utf-8"))
    except ET.ParseError as e:
        raise C.ScifigError("%s is not well-formed XML (%s); only SVG sources can be restyled. "
                            "For a PNG/TIFF source, rebuild the figure from its data with `build`." % (svg_in, e))
    if _tag(root) != "svg":
        raise C.ScifigError("%s has no <svg> root element" % svg_in)
    before = _signature(root)
    vb = _viewbox(root)
    changes, notes = {}, []
    # ---- canvas size
    if width_mm:
        if vb:
            aspect = vb[3] / vb[2]
        else:
            w, h = _length(root.get("width"), 0) or 1.0, _length(root.get("height"), 0) or 1.0
            aspect = h / w
        new_w, new_h = float(width_mm), round(float(width_mm) * aspect, 2)
        old_w = _length(root.get("width"), 0)
        root.set("width", "%gmm" % new_w)
        root.set("height", "%gmm" % new_h)
        changes["size_mm"] = [new_w, new_h]
        notes.append("canvas resized to %g x %g mm; text and strokes are kept in proportion "
                         "unless font_scale / stroke_scale is given" % (new_w, new_h))
    # ---- fonts
    sizes = []

    def walk(el, inherited):
        size = _font_size(el, inherited) or 8.0 * 96 / 72.0
        if _tag(el) == "text":
            sizes.append(size)
        for ch in el:
            walk(ch, size)
    walk(root, 8.0 * 96 / 72.0)
    median = sorted(sizes)[len(sizes) // 2] if sizes else None
    wanted_pt = None
    if styles:
        wanted_pt = float(styles["axes"]["label_size"])
        font_family = font_family or ", ".join(styles["font"]["families"])
        palette = palette or list(styles["palette"]["colors"])
    fs = font_scale
    if wanted_pt and median and abs(font_scale - 1.0) < 1e-9:
        # scale every font so the median label size becomes the preset's label size
        fs = wanted_pt * 96 / 72.0 / median
    if fs and abs(fs - 1.0) > 1e-9:
        for el in root.iter():
            if _tag(el) == "text":
                own = _font_size(el, median)
                _set_font_size(el, round(own * fs, 2))
            elif _tag(el) == "tspan" and (get_prop(el, "font-size") or "font" in _style_dict(el)):
                _set_font_size(el, round(_font_size(el, median) * fs, 2))
        changes["font_scale"] = round(fs, 3)
        notes.append("all font sizes multiplied by %.2f" % fs)
    if font_family:
        for el in root.iter():
            if _tag(el) == "text":
                _set_font_family(el, font_family)
        changes["font_family"] = font_family
        notes.append("font family set to %s" % font_family)
    # ---- stroke widths
    if abs(stroke_scale - 1.0) > 1e-9:
        n = 0
        for el in root.iter():
            v = get_prop(el, "stroke-width")
            if v and _tag(el) != "text":
                try:
                    set_prop(el, "stroke-width", "%.3g" % max(0.2, float(str(v).replace("px", "")) * stroke_scale))
                    n += 1
                except ValueError:
                    pass
        changes["stroke_widths_changed"] = n
        notes.append("%d stroke widths multiplied by %.2f" % (n, stroke_scale))
    # ---- colour palette
    if palette:
        colors = PALETTES.get(palette) if isinstance(palette, str) else list(palette)
        if not colors:
            raise C.ScifigError("unknown palette %r (available: %s)" % (palette, ", ".join(PALETTES)))
        seen, mapping = [], {}
        for el in root.iter():
            t = _tag(el)
            if t in TEXT_TAGS or t in ("text", "metadata"):
                continue
            h = _to_hex(get_prop(el, "fill"))
            if h and h not in ("#ffffff", "#000000") and not _is_grey(h) and h not in seen:
                seen.append(h)
        mapping = {h: colors[i % len(colors)] for i, h in enumerate(seen)}
        for el in root.iter():
            h = _to_hex(get_prop(el, "fill"))
            if h in mapping:
                set_prop(el, "fill", mapping[h])
        changes["fill_colours"] = mapping
        notes.append("%d coloured fills remapped to the palette %s" % (len(mapping), palette))
    # ---- background
    removed = 0
    if transparent:
        W, H = (vb[2], vb[3]) if vb else (_length(root.get("width"), 0), _length(root.get("height"), 0))
        candidates = [(el, _length(el.get("width"), W), _length(el.get("height"), H))
                      for el in root.iter() if _tag(el) == "rect"]
        try:
            import scifig_verify as V
            for el in root.iter():
                if _tag(el) in ("path", "polygon") and el.get("d" if _tag(el) == "path" else "points"):
                    pts = V.parse_path(el.get("d") or "")[0] if _tag(el) == "path" else V.parse_path(
                        "M " + " L ".join(el.get("points").replace(",", " ").split()))[0]
                    if pts:
                        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                        candidates.append((el, max(xs) - min(xs), max(ys) - min(ys)))
        except Exception:  # noqa: BLE001
            pass
        for el, w, h in candidates:
            if w and h and W and H and w >= 0.2 * W and h >= 0.2 * H and w * h >= 0.2 * W * H and \
                    _to_hex(get_prop(el, "fill")) in ("#ffffff", None):
                set_prop(el, "fill", "none")
                removed += 1
        changes["background"] = "transparent (%d white background rectangle(s) removed)" % removed
        notes.append("background made transparent; the figure keeps its own viewBox")
    # ---- title
    for el in root.findall("{%s}title" % SVG_NS):
        root.remove(el)
    t = ET.Element("{%s}title" % SVG_NS)
    t.text = title or os.path.splitext(os.path.basename(svg_in))[0]
    root.insert(0, t)
    # ---- verify: content unchanged
    after = _signature(root)
    checks = [{"id": "text_preserved", "status": "pass" if before[0] == after[0] else "fail",
               "detail": "%d text strings unchanged" % len(after[0]) if before[0] == after[0] else
               "text content differs from the source"},
              {"id": "geometry_preserved", "status": "pass" if before[1] == after[1] else "fail",
               "detail": "%d geometric attributes unchanged" % len(after[1]) if before[1] == after[1] else
               "paths or positions differ from the source"},
              {"id": "text_is_live", "status": "pass" if after[0] else "warn",
               "detail": "%d live text objects; labels stay editable" % len(after[0]) if after[0] else
               "no live text: the source has outlined text, only colours, strokes and size can be changed"}]
    meta = ET.Element("{%s}metadata" % SVG_NS)
    meta.set("id", "scifig-restyle")
    meta.text = json.dumps({"generator": "scifig", "operation": "restyle", "source": os.path.basename(svg_in),
                            "source_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                            "changes": changes}, ensure_ascii=False)
    root.insert(1, meta)
    stem = figure_id or os.path.splitext(os.path.basename(svg_in))[0]
    svg_out = os.path.join(out_dir, stem + ".svg")
    if os.path.abspath(svg_out) == os.path.abspath(svg_in):
        svg_out = os.path.join(out_dir, stem + "_restyled.svg")
    ET.ElementTree(root).write(svg_out, encoding="utf-8", xml_declaration=True)
    with open(svg_out, "a", encoding="utf-8") as fh:
        fh.write("\n")
    exports = [{"path": os.path.basename(svg_out), "format": "svg", "sha256": C.sha256_file(svg_out),
                "bytes": os.path.getsize(svg_out), "text_objects": len(after[0]),
                "size_mm": changes.get("size_mm") or ([round((_length(root.get("width"), 0) or 0) * 25.4 / 96, 2),
                                                        round((_length(root.get("height"), 0) or 0) * 25.4 / 96, 2)]),
                "note": "text kept as <text>; fonts, strokes, colours and size changed only"}]
    # ---- raster / PDF exports through whatever renderer is installed
    conv = _rasteriser()
    wm = exports[0]["size_mm"][0]
    if conv and wm:
        png = os.path.join(out_dir, stem + ".png")
        if _convert(conv, svg_out, png, dpi, wm) and (_ink_ratio(png) or 0) > 0.002:
            exports.append({"path": os.path.basename(png), "format": "png", "sha256": C.sha256_file(png),
                            "bytes": os.path.getsize(png), "dpi": dpi,
                            "pixels": _png_pixels(png), "mode": _png_mode(png),
                            "note": "rendered with %s at %d dpi" % (conv[0], dpi)})
        else:
            if os.path.exists(png):
                os.remove(png)
            notes.append("the PNG render came out (almost) empty and was discarded; %s cannot render this "
                         "SVG faithfully. Open the SVG in a browser to export a PNG." % conv[0])
        pdf = os.path.join(out_dir, stem + ".pdf")
        if _convert(conv, svg_out, pdf, None, wm, pdf=True):
            exports.append({"path": os.path.basename(pdf), "format": "pdf", "sha256": C.sha256_file(pdf),
                            "bytes": os.path.getsize(pdf), "size_mm": exports[0]["size_mm"],
                            "fonts_embedded": None,
                            "note": "rendered with %s; font embedding depends on that renderer" % conv[0]})
    else:
        notes.append("PNG/PDF previews were not produced: no SVG rasteriser (cairosvg, rsvg-convert, "
                     "inkscape or Chromium) is installed. Open the SVG in a browser to export them.")
    return {"svg_in": svg_in, "svg_out": svg_out, "exports": exports, "checks": checks,
            "changes": changes, "notes": notes, "n_texts": len(after[0]), "n_geom": len(after[1])}


def _rasteriser():
    """Return [name, command] of the most reliable installed SVG renderer, or None.

    ImageMagick is deliberately not used: its built-in SVG renderer silently drops
    <use> elements and styled text, which produces an almost empty picture.
    """
    try:
        import cairosvg  # noqa: F401
        return ["cairosvg"]
    except Exception:  # noqa: BLE001
        pass
    for exe in ("rsvg-convert", "inkscape"):
        path = shutil.which(exe)
        if path:
            return [exe, path]
    for exe in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        path = shutil.which(exe)
        if path:
            return ["chromium", path]
    return None


def _convert(conv, svg, out, dpi, width_mm, pdf=False):
    """Render svg to png (at dpi) or pdf; returns True when a usable file was written."""
    try:
        if conv[0] == "cairosvg":
            import cairosvg
            if pdf:
                cairosvg.svg2pdf(url=svg, write_to=out)
            else:
                cairosvg.svg2png(url=svg, write_to=out, dpi=dpi, background_color="white")
            return os.path.isfile(out)
        exe = conv[-1]
        if conv[0] == "rsvg-convert":
            cmd = [exe, "-f", "pdf" if pdf else "png", "-o", out, svg]
            if not pdf:
                cmd += ["--dpi-x", str(dpi), "--dpi-y", str(dpi)]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
            return os.path.isfile(out)
        if conv[0] == "inkscape":
            cmd = [exe, "--export-type=" + ("pdf" if pdf else "png"), "--export-filename=" + out, svg]
            if not pdf:
                cmd.insert(1, "--export-dpi=%d" % dpi)
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
            return os.path.isfile(out)
        if pdf:
            return False            # headless Chromium prints on a paper page, not tightly cropped
        # no device scale factor: the page itself is sized in real pixels, which Chromium honours exactly
        css_w = max(64, int(round(width_mm / 25.4 * dpi)))
        css_h = max(64, int(round(css_w * _aspect(open(svg, "r", encoding="utf-8", errors="replace").read()))))
        tmpdir = tempfile.mkdtemp(prefix="scifig-render-")
        page = os.path.join(tmpdir, "view.html")
        with open(page, "w", encoding="utf-8") as fh:
            # an <img> that fills the viewport: Chromium then scales the SVG exactly once
            fh.write('<!doctype html><html><body style="margin:0;background:transparent">'
                     '<img src="file://%s" style="display:block;width:%dpx;height:%dpx"></body></html>'
                     % (os.path.abspath(svg), css_w, css_h))
        cmd = [exe, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
               "--default-background-color=00000000",
               "--window-size=%d,%d" % (css_w, css_h + 64), "--screenshot=" + os.path.abspath(out),
               "file://" + page]
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
        _trim(out)
        return os.path.isfile(out)
    except Exception:  # noqa: BLE001
        return False


def _aspect(svg_raw):
    m = re.search(r'<svg[^>]*\bviewBox="([^"]+)"', svg_raw)
    if m:
        v = [float(x) for x in re.split(r"[ ,]+", m.group(1).strip())]
        if len(v) == 4 and v[2] > 0:
            return v[3] / v[2]
    m = re.search(r'\bheight="([\d.]+)\s*(mm|px|pt)"', svg_raw)
    h = float(m.group(1)) * {"mm": 96 / 25.4, "px": 1.0, "pt": 96 / 72}[m.group(2)] if m else 1.0
    m = re.search(r'\bwidth="([\d.]+)\s*(mm|px|pt)"', svg_raw)
    w = float(m.group(1)) * {"mm": 96 / 25.4, "px": 1.0, "pt": 96 / 72}[m.group(2)] if m else 1.0
    return (h / w) if w else 1.0


def _trim(path):
    """Cut uniform borders (blank page area) off a screenshot, keeping 3 px of margin."""
    try:
        from PIL import Image, ImageChops
        im = Image.open(path)
        if im.mode == "RGBA":
            mask = im.split()[3]
            box = mask.point(lambda v: 255 if v > 0 else 0).getbbox()
        else:
            im = im.convert("RGB")
            box = ImageChops.difference(im, Image.new("RGB", im.size, im.getpixel((0, 0)))).convert("L").point(
                lambda v: 255 if v > 12 else 0).getbbox()
        if box:
            x0, y0, x1, y1 = box
            im = im.crop((max(0, x0 - 3), max(0, y0 - 3), min(im.size[0], x1 + 3), min(im.size[1], y1 + 3)))
        im.save(path)
    except Exception:  # noqa: BLE001
        pass


def _ink_ratio(path):
    """Share of pixels that differ from the background; guards against empty renders."""
    try:
        from PIL import Image, ImageChops
        im = Image.open(path)
        if im.mode == "RGBA":
            alpha = im.split()[3]
            return 1.0 - alpha.histogram()[0] / float(im.size[0] * im.size[1])
        im = im.convert("RGB")
        px = im.load()
        w, h = im.size
        step = max(1, (w * h) // 400000)
        bg = px[0, 0]
        n = hit = 0
        for yy in range(0, h, step):
            for xx in range(0, w, step):
                n += 1
                p = px[xx, yy]
                if max(abs(p[i] - bg[i]) for i in range(3)) > 24:
                    hit += 1
        return hit / float(n or 1)
    except Exception:  # noqa: BLE001
        return None


def _png_pixels(path):
    try:
        from PIL import Image
        im = Image.open(path)
        return list(im.size)
    except Exception:  # noqa: BLE001
        return None


def _png_mode(path):
    try:
        from PIL import Image
        return Image.open(path).mode
    except Exception:  # noqa: BLE001
        return None
