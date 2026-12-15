# 示例（虚构数据，仅用于说明用法）

本目录的所有数据与输出均为示例，不是平台固定案例的答案，也不对应任何真实实验。

## 运行

```bash
cd examples/bar_line
python3 ../../scripts/scifig_build.py build --spec spec.json --out output
```

## 输入

- `bar_line/spec.json`：图表规格。面板 a 为分组柱状图（标准差误差线、数值标签、样本量标注、显著性括号）；面板 b 为两条折线加误差带（内联数据）。图幅按 Nature 单栏 89 × 60 mm，带“示例 EXAMPLE”水印。
- `bar_line/data/example_source_data.csv`：面板 a 的源数据（虚构）。

## 其他示例

- `schematic_auto/spec.json`：一张不写坐标的机制图。运行 `python3 ../../scripts/scifig_build.py build --spec spec.json --out output`，节点会按关系自动分层排布。
- `restyle/input/example.svg`：一个手写的小 SVG。运行 `python3 ../../scripts/scifig_build.py restyle --svg input/example.svg --preset nature --palette okabe-ito --out output`，可以看到只改样式、文字和位置不变的效果。

## 示意输出

`bar_line/output/` 中保存了文本类输出：

- `data_map.csv`：每个图元对应的源文件、行号、列名与数值
- `checks.json`：自动校验结果
- `result.json`：结构化结果
- `caption_draft.md`：图注草稿
- `figure_spec.json`：解析后的规格

位图与矢量图（`example_fig1.svg`、`.pdf`、`.png`）需在本地运行上面的命令生成，图面右下角带有“示例 EXAMPLE”水印。
