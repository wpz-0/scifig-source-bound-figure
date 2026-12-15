# -*- coding: utf-8 -*-
"""Draft a figure spec from a data table, so a correct first figure is one command away.

    python3 scifig_build.py draft --data TABLE [--task task.md] [--type bar|line|dot|scatter|box|heatmap]
                                   [--x COL] [--y COL] [--series COL] [--error COL] [--out spec.json]

The draft is a starting point: every guess is listed under "_draft" in the spec and
must be checked against the task text.  Nothing is drawn here; `build` draws.
"""
import os
import re

import scifig_common as C

MEAN_RE = re.compile(r"mean|avg|average|^val|value|median|均值|平均|中位|表达|expression|fold|倍|浓度|conc|%|rate|比率", re.I)
ERR_RE = re.compile(r"^(sd|std|se|sem|stderr|error|err|ci|lo_?95|hi_?95|下限|上限|lower|upper)$|(_sd|_se|_std|_err|±|标准差|标准误|误差|偏差)", re.I)
ERR_TYPE = [(r"^se$|sem|stderr|标准误", "se"), (r"^ci|95|置信", "ci95"), (r"range|范围|min|max|下限|上限|lower|upper", "range")]
N_RE = re.compile(r"^(n|n_|样本|sample|count|重复|rep)", re.I)
ID_RE = re.compile(r"^(id|no|编号|序号|sample|样本|name|名称|subject|group|组|组别|genotype|基因型|treatment|处理|condition|条件|品种|species|物种|品系|strain|day|time|hour|week|时间|小时|天|周|浓度|dose|剂量)", re.I)
JOURNALS = [("nature", r"nature|自然"), ("science", r"science|科学"), ("cell-press", r"\bcell\b|cell press|细胞"),
            ("plos", r"plos"), ("ieee", r"ieee"), ("cn-journal", r"中文|中华|学报|cn-?journal")]
PALETTES = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442", "#999999"]


def _is_num(col, rows):
    vals = [C.to_num(C.cell(r, col)) for r in rows]
    ok = [v for v, f in vals if f in ("ok", "censored")]
    return len(ok) >= max(1, int(len(rows) * 0.8)), ok


def _profile(rows, columns):
    out = []
    for c in columns:
        if str(c).startswith("_"):
            continue
        numeric, ok = _is_num(c, rows)
        uniq = []
        for r in rows:
            s = C.cell_str(r, c)
            if s and s not in uniq:
                uniq.append(s)
        out.append({"col": c, "numeric": numeric, "n_unique": len(uniq), "values": uniq[:12],
                    "min": min(ok) if ok else None, "max": max(ok) if ok else None})
    return out


def _pick(prof, pred, exclude=()):
    best, score = None, -1
    for p in prof:
        if p["col"] in exclude:
            continue
        s = pred(p)
        if s is not None and s > score:
            best, score = p, s
    return best


def _looks_numeric(x):
    return sum(1 for v in x["values"] if C.to_num(v)[1] in ("ok", "censored")) >= max(1, int(len(x["values"]) * 0.8))


def guess_type(prof, rows, task_hint):
    """Return (type, mapping, notes) for the most plausible reading of the table."""
    nums = [p for p in prof if p["numeric"]]
    texts = [p for p in prof if not p["numeric"]]
    notes = []
    first = prof[0]
    if len(prof) >= 3 and all(p["numeric"] for p in prof[1:]) and (
            not first["numeric"] or first["n_unique"] >= len(rows)):
        # wide table: first column is the category, every other column is a series
        x = first
        nums = [p for p in prof[1:] if p["numeric"]]
        series, used_err = {}, set()
        for p in nums:
            base = re.sub(r"[\s_\-]", "", p["col"].lower())
            e = None
            for q in nums:
                if q is p:
                    continue
                tail = re.sub(r"[\s_\-]", "", q["col"].lower()).replace(base, "", 1)
                if base and tail and re.fullmatch(r"(sd|se|sem|std|err|error|ci95?)", tail):
                    e = q["col"]
                    break
            if e:
                used_err.add(e)
            series[p["col"]] = {"y": p["col"]}
            if e:
                series[p["col"]]["error"] = e
        for e in used_err:
            series.pop(e, None)
        t = "line" if _looks_numeric(x) or re.search(r"time|day|hour|week|时间|小时|天|周|dose|浓度", x["col"], re.I) else "bar"
        m = {"format": "wide", "x": x["col"], "series_columns": series}
        if used_err:
            m["error_type"] = "se" if any(re.search(r"(^|_)se($|_)", str(e), re.I) for e in used_err) else "sd"
            if t == "line":
                m["error_style"] = "band"
        notes.append("wide table: column %r is the category, the other %d numeric columns are series" % (x["col"], len(series)))
        notes.append("set axes.ylabel to the measured quantity with its unit")
        if first["numeric"]:
            notes.append("every column is numeric and each row has its own %r value: read as a wide table. "
                         "If %r is a continuous variable, use --type scatter instead" % (first["col"], first["col"]))
        return t, m, notes
    x = _pick(texts, lambda p: 3 if ID_RE.search(p["col"]) else (2 if 2 <= p["n_unique"] <= 30 else 1))
    series = None
    if x is not None and len(texts) >= 2:
        cands = [p for p in texts if p is not x and 2 <= p["n_unique"] <= 12]
        if cands:
            series = cands[0]
            if x["n_unique"] <= 3 and series["n_unique"] > x["n_unique"]:
                x, series = series, x
    y = _pick(nums, lambda p: 3 if MEAN_RE.search(p["col"]) else (1 if p["col"] not in ("n",) else None))
    if y is None and nums:
        y = nums[0]
    err = None
    if y is not None:
        for p in nums:
            if p is not y and ERR_RE.search(p["col"]):
                err = p
                break
    n = _pick(prof, lambda p: 2 if N_RE.match(p["col"]) else None)
    rest = [p for p in nums if p is not y and p is not err and p is not n]
    etype = "sd"
    if err is not None:
        for pat, t in ERR_TYPE:
            if re.search(pat, err["col"], re.I):
                etype = t
                break
    if x is None and len(rest) >= 1 and y is not None:
        # no category column: a scatter plot of the first numeric column against the second
        ordered = [p for p in prof if p["numeric"]]
        xx, yy = ordered[0], ordered[1]
        extra = [p["col"] for p in ordered[2:]]
        if extra:
            notes.append("numeric column(s) not drawn: %s (add mapping.size or mapping.color to use them)" % ", ".join(extra))
        m = {"x": xx["col"], "y": yy["col"]}
        if series is not None:
            m["series"] = series["col"]
        return "scatter", m, notes + ["numeric columns without a category column: drawn as a scatter plot of %r (x) vs %r (y)"
                                      % (xx["col"], yy["col"])]
    if x is None or y is None:
        raise C.ScifigError("could not decide which column is the category and which is the value; "
                            "pass --x COL --y COL (columns: %s)" % ", ".join(p["col"] for p in prof))
    per = {}
    for r in rows:
        per.setdefault(C.cell_str(r, x["col"]), []).append(C.to_num(C.cell(r, y["col"]))[0])
    reps = min(len(v) for v in per.values()) if per else 0
    if err is None and series is None and reps >= 4:
        m = {"x": x["col"], "y": y["col"]}
        if n is not None:
            m["n"] = n["col"]
        return "box", m, notes + ["each category has %d or more repeated values and no error column: drawn as a box plot" % reps]
    m = {"x": x["col"], "y": y["col"]}
    if series is not None:
        m["series"] = series["col"]
    if err is not None:
        m["error"] = err["col"]
        m["error_type"] = etype
    if n is not None:
        m["n"] = n["col"]
    if reps == 1 and _looks_numeric(x):
        m.pop("series", None)
        return "line", m, notes + ["one value per category and numeric categories: drawn as a line chart"]
    return "bar", m, notes


def read_task(path):
    """Pull figure type, journal, size and colour hints out of a task text."""
    hint = {}
    if not path or not os.path.isfile(path):
        return hint
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        t = fh.read()
    low = t.lower()
    for name, pat in JOURNALS:
        if re.search(pat, low):
            hint["preset"] = name
            break
    m = re.search(r"(\d{2,3}(?:\.\d)?)\s*mm", low)
    if m:
        hint["width_mm"] = float(m.group(1))
    elif re.search(r"double|双栏|183|two.column|full.page|通栏", low):
        hint["width_mm"] = 183.0
    elif re.search(r"single|单栏|89|one.column", low):
        hint["width_mm"] = 89.0
    if re.search(r"色盲|colorblind|colour-blind|color-blind|okabe", low):
        hint["palette"] = "okabe-ito"
    for pat, tt in ((r"折线|line chart|line plot|曲线", "line"), (r"箱线|box ?plot|boxplot", "box"),
                    (r"散点|scatter", "scatter"), (r"热图|heat ?map|heatmap", "heatmap"),
                    (r"点图|dot plot", "dot"), (r"条形图|横条|horizontal bar", "barh"), (r"柱状|bar chart|柱图", "bar")):
        if re.search(pat, low):
            hint["type"] = tt
            break
    return hint


def draft(data, out, task=None, type_hint=None, x=None, y=None, series=None, error=None, sheet=None, header_row=0):
    table = C.load_table(data, sheet, header_row)
    rows, columns = table["rows"], table["columns"]
    if not rows:
        raise C.ScifigError("%s has no data rows (check --header-row)" % data)
    prof = _profile(rows, columns)
    hint = read_task(task)
    notes = []
    if x or y or series or error:
        missing = [c for c in (x, y, series, error) if c and not C.find_column(columns, c)]
        if missing:
            raise C.ScifigError("column(s) not found in %s: %s (columns: %s)" % (data, ", ".join(missing), ", ".join(columns)))
    guessed, m, notes = guess_type(prof, rows, None)
    ttype = type_hint or hint.get("type") or guessed
    for tt in ("heatmap", "scatter", "box", "line", "dot", "barh", "bar"):
        if tt in ttype:
            ttype = tt
            break
    if ttype not in ("heatmap",) and ttype != guessed:
        # keep the guessed mapping when the requested type can use it
        if ttype in ("line", "dot", "bar", "barh") and guessed in ("line", "dot", "bar", "barh", "box"):
            m.pop("n", None) if ttype != "box" else None
        elif ttype == "box" and not m.get("series") and not m.get("error") and not m.get("series_columns"):
            m = {"x": m.get("x"), "y": m.get("y")}
        else:
            raise C.ScifigError("figure type %r cannot use the columns guessed for a %s chart (%s); "
                                "pass --x COL --y COL" % (ttype, guessed, ", ".join(p["col"] for p in prof)))
        notes.append("figure type %s taken from the task text instead of the guessed %s" % (ttype, guessed))
    if x and y:
        m = {"x": x, "y": y}
        if series:
            m["series"] = series
        if error:
            m["error"] = error
            m["error_type"] = "sd"
        ttype = ttype or "bar"
    if ttype == "heatmap":
        nums = [p["col"] for p in prof if p["numeric"]]
        first = prof[0]["col"]
        if len(nums) < 2:
            raise C.ScifigError("a heat map needs a label column and at least two numeric columns; "
                                "columns found: %s" % ", ".join(p["col"] for p in prof))
        m = {"row": first, "columns": nums}
        notes = ["heat map: rows = %r, coloured columns = %s; set axes.clabel to the quantity and unit" % (first, nums)]
    panel = {"id": "a", "label": "a", "type": ttype,
             "data": {"file": os.path.basename(data)},
             "mapping": m,
             "axes": {"xlabel": m.get("x"), "ylabel": m.get("y") if ttype != "heatmap" else None}}
    panel["axes"] = {k: v for k, v in panel["axes"].items() if v is not None}
    if ttype == "barh":
        panel["type"] = "barh"
    if ttype in ("bar", "barh") and m.get("error"):
        panel["mapping"]["value_labels"] = False
    spec = {"schema": "scifig-spec/1", "figure_id": "fig1", "size_mm": [89, 60],
            "style": {"preset": hint.get("preset", "default")}, "legend": {"shared": True},
            "panels": [panel], "_draft": {"data_file": os.path.abspath(data), "sheet": table["sheet"],
                                           "header_row": table["header_row"], "guessed_type": ttype,
                                           "notes": notes, "task_hints": hint}}
    if hint.get("width_mm"):
        w = hint["width_mm"]
        spec["size_mm"] = [w, round(w * 0.62, 1)]
    if hint.get("palette") == "okabe-ito":
        spec["style"]["overrides"] = {"palette": {"colors": PALETTES}}
    C.dump_json(spec, out)
    return spec


def print_draft(spec, out):
    d = spec["_draft"]
    p = spec["panels"][0]
    print("== DRAFT SPEC ==")
    print("written to %s" % out)
    print("type %s | x=%r | y=%r | series=%r | error=%r" % (
        p["type"], p["mapping"].get("x"), p["mapping"].get("y"), p["mapping"].get("series") or p["mapping"].get("series_columns"),
        p["mapping"].get("error")))
    for n in d["notes"]:
        print("  note: %s" % n)
    print("task hints used: %s" % (", ".join("%s=%s" % kv for kv in d["task_hints"].items()) or "none"))
    print("next: check the mapping against the task text, fix labels/units in 'axes', then run build")
