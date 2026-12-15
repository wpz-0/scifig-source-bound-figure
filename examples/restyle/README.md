# 示例：修改已有 SVG 的样式（虚构图，仅用于说明用法）

`input/example.svg` 是为演示 `restyle` 手写的柱状图，数据是虚构的。

```bash
python3 ../../scripts/scifig_build.py restyle --svg input/example.svg --preset nature --width-mm 89 --out output
```

运行后 `output/` 中会得到改样式后的 `example.svg`、`example.png` 和 `result.json`。`result.json` 的 `checks` 里 `text_preserved` 和 `geometry_preserved` 应为 `pass`，`change_record[0].changed` 列出实际改动的项（尺寸、字号、字体、配色、背景）。
