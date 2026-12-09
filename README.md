# scifig：源数据可追溯的科研图稿生成与编辑

scifig 是一个可被 Agent 调用的 Skill：从源数据表、统计结果或原论文材料出发生成科研图表和机制示意图，按期刊样式预设调整格式，自动校验“图上的每个图元能否回到源数据的哪一行、哪一列”，并交付可编辑的 SVG、嵌入字体的 PDF 和高分辨率 PNG/TIFF。

本仓库对应 Agentic Science Playground 题目「科研数据图表生成与编辑 Skill」的参赛作品。`examples/` 目录中的数据均为虚构示例，仅用于说明用法。

## 解决的问题

科研图常见的失败是“画得像但不准”：柱高与源数据表对不上、图例与系列错配、坐标轴单位或量级写错、科学实体名称拼错、中文显示为方框、导出的是位图或文字被转曲无法再改，以及没有人能说清每根柱子的数值来自哪一行。scifig 把“数据到图元”的映射写成一份规格，由同一份规格完成绘制和独立校验。

## 目录结构

```
SKILL.md                  Skill 本体：触发条件、执行流程、规则与异常处理
README.md                 本文件
presets/styles.json       期刊样式预设（Nature、Science、Cell Press、PLOS、IEEE、中文期刊、通用）
scripts/
  scifig_build.py         命令行入口：inspect / build / audit
  scifig_render.py        按规格绘图并记录“图元 → 源文件行列”映射
  scifig_verify.py        重新读取 SVG 与源文件，反算数值并逐项校验
  scifig_common.py        表格读取、数值解析、样式合并、字体覆盖检查
references/
  spec_format.md          规格文件完整字段说明
  style_presets.md        期刊预设与可覆盖项
  validation_checklist.md 六类检查点与容差
  method.md               方法、验证记录与边界
examples/
  README.md               示例说明
  bar_line/spec.json      示例规格：分组柱状图 + 误差带折线图（Nature 单栏）
  bar_line/data/…          示例数据（虚构）
  bar_line/output/…        示例输出的文本部分：映射表、校验结果、图注草稿
```

## 安装与依赖

```bash
pip install numpy matplotlib openpyxl
# 可选：用于检查 PDF 字体嵌入和读取 PDF 文本
pip install pymupdf
```

matplotlib ≥ 3.5（需要逐字符字体回退与约束布局）。字体方面，脚本会自动在系统中查找能覆盖中文的字体（Noto Sans CJK、思源黑体、文泉驿、微软雅黑等）；Linux 上可安装 `fonts-noto-cjk`。

## 快速开始

```bash
S=scripts

# 1. 勘察输入：case.json 的任务说明与 output_contract、数据表的列与取值、PDF 页数、可用中文字体
python3 $S/scifig_build.py inspect --input /path/to/case --out work/inspect.json

# 2. 写规格文件 spec.json（见 references/spec_format.md）

# 3. 构建：导出 SVG/PDF/PNG，写出映射表与校验报告
python3 $S/scifig_build.py build --spec spec.json --case /path/to/case/case.json --out output --work work

# 4. 修改样式或标签后，用上一次的 figure_spec.json 作为基线重建，确认数据映射未变
python3 $S/scifig_build.py build --spec spec.json --baseline output/figure_spec.json --out output

# 5. 审查已有的 SVG（例如任务给的是待修改的矢量图）
python3 $S/scifig_build.py audit --svg existing.svg --spec spec.json --out work/audit.json
```

## 最小示例

下面的示例使用虚构数据，输出已在图面上标注“示例 EXAMPLE”。

```bash
cd examples/bar_line
python3 ../../scripts/scifig_build.py build --spec spec.json --out output
```

规格（节选）：

```json
{
  "schema": "scifig-spec/1",
  "case_id": "example",
  "figure_id": "example_fig1",
  "size_mm": [89, 60],
  "style": {"preset": "nature"},
  "legend": {"shared": true},
  "panels": [
    {"id": "a", "label": "a", "type": "bar",
     "data": {"file": "data/example_source_data.csv"},
     "mapping": {"x": "组别", "y": "均值", "series": "处理", "error": "标准差",
                 "error_type": "sd", "n": "n", "value_labels": true},
     "axes": {"xlabel": "基因型", "ylabel": "相对表达量 (倍)", "ylim": [0, 3.2]}}
  ]
}
```

输出：

- `example_fig1.svg`、`example_fig1.pdf`、`example_fig1.png`
- `figure_spec.json`：解析后的规格
- `data_map.csv`：每个图元对应的源文件、行、列、数值
- `checks.json`、`result.json`：校验结果与结构化结果
- `caption_draft.md`：图注草稿

## 输入格式

| 类型 | 支持情况 |
|-|-|
| CSV / TSV / 制表符文本 | 自动识别分隔符与编码（UTF-8、GB18030） |
| Excel（.xlsx / .xlsm） | 需 openpyxl；可指定工作表与表头行 |
| JSON | 对象数组或 `{columns, rows}` |
| Markdown 表格 | 管道表格 |
| 仅存在于论文正文、表图、图注中的数值 | 写入规格的 `data.inline`，每个值标注来源位置 |

## 方法

1. **规格即事实来源**。规格声明每个面板读取的文件、工作表、表头行、行筛选，以及列到图元的映射。脚本只按规格绘制，不做任何数据补全。
2. **图元可寻址**。每个柱、点、误差线、箱体、色块、节点、连线在 SVG 中都有稳定的 `id`，映射表把 `id` 对应到源文件行列与数值；`data_map.csv` 与 SVG 内嵌的 `<metadata id="scifig-meta">` 都记录这份映射。
3. **从图回到数据的独立校验**。校验器不使用渲染时的内存数值，而是重新解析 SVG 的路径坐标，按坐标轴背景框和坐标范围反算出数值，再重新打开源文件读取对应行列的值进行比较。柱高、点位置、误差线、误差带、箱体、中位线、热图颜色都这样核对。篡改图面、改动源数据或映射写错都会被发现。
4. **样式规则化**。期刊要求写成可复用的预设（尺寸、字号、线宽、配色、导出分辨率），修改期刊只改一个字段。
5. **保持来源的修改**。改样式或标签时以旧规格为基线重建，逐图元比较源文件、行列与数值是否一致，保证改样式不改变数据含义。
6. **字体覆盖检查**。绘制前检查所有文字的字符是否被可用字体覆盖，必要时用字体列表逐字符回退；无法覆盖的字符明确报告。
7. **可编辑与可复现的导出**。SVG 文字保持为文本，PDF 嵌入 TrueType 字体，位图 600 dpi、RGB；同一规格重复构建得到逐字节相同的 SVG。

详细说明与验证记录见 `references/method.md`。

## 适用范围与限制

- 适用：柱状图、分组/堆叠柱状图、横条图、折线图、误差带、散点图、箱线图、热图、多面板组合，以及由实体与关系描述的机制示意图和流程图。
- 不负责统计方法选择与显著性计算；显著性标记只能从来源照录。箱线图统计量和可选趋势线由脚本计算并在报告中标注。
- 不处理三维图、地图和位图描改。
- 期刊预设是公开投稿要求的近似汇总，投稿前请核对期刊最新指南。

## 许可

本仓库代码与文档可自由用于科研与教学，引用时请注明来源于本仓库。
