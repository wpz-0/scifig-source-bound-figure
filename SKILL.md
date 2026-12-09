---
name: scifig-source-bound-figure
description: 科研数据图表生成与编辑。从源数据表、统计结果或原论文材料出发，生成柱状图/折线图/散点图/箱线图/热图/机制示意图，按期刊样式预设调样式，自动校验图元与源数据是否一致、图例与标注是否齐备，并交付可编辑 SVG、嵌入字体的 PDF、高分辨率 PNG 和图元到源数据行的映射表。当任务要求“根据数据/表格/论文画图”“重绘某图”“改期刊格式/样式”“检查图例、坐标轴、单位、误差线”“需要可编辑的矢量图或源文件”时使用。不负责统计方法选择与显著性计算。
---

# scifig：源数据可追溯的科研图稿

**一句话流程**：`inspect` 勘察输入 → 读源材料 → 写一份图表规格 `spec.json` → `build` 一键出图并自动校验 → 看校验报告，改规格再 `build`（最多 3 轮）→ 确认 `result.json` 的 `output_contract` 字段都已填写 → 结束。

本 Skill 的目录记为 `$SKILL_DIR`（即本 `SKILL.md` 所在目录；评测环境中通常是 `/skills/weekly-skill`）。下文命令里的 `$SKILL_DIR` 请替换为实际路径。

```bash
S="$SKILL_DIR/scripts"
python3 $S/scifig_build.py inspect --input /input --out /app/work/inspect.json
python3 $S/scifig_build.py build --spec /app/work/spec.json --case /input/case.json --out /app/output --work /app/work
python3 $S/scifig_build.py audit --svg /input/existing.svg --spec /app/work/spec.json --out /app/work/audit.json
```

依赖：Python 3.8+、numpy、matplotlib（≥3.5）、fontTools（matplotlib 自带）；可选 openpyxl（读 .xlsx）、PyMuPDF（检查 PDF 字体嵌入和读 PDF 文本）。缺可选依赖时会自动降级并在报告中说明，不会中断出图。

## 第 1 步：勘察输入（1 次命令）

运行 `inspect`。它会输出：`case.json` 的顶层键、所有像任务说明的长文本、`output_contract` 的字段名、输入目录里的全部文件；对表格给出列名、行数、每列是数值还是文本以及取值范围；对 PDF 给出页数和首页文字；最后列出可用的中文字体。

**必须阅读 `task.md` 和 `case.json` 中的任务原文**，确认：要画什么图型、横纵轴是什么、误差线含义、目标期刊或尺寸、需要哪些输出。如果任务给的是一张已有的图（SVG/PNG/PDF）要求修改，先用 `audit`（SVG）或平台的 PDF/OCR 工具读出原图的文字和尺寸，再回到源数据重建规格；**不要在位图上直接涂改**。

## 第 2 步：确定源数据与图元映射（最重要的一步）

1. **找源数据**。优先使用输入目录里的表格文件（CSV/TSV/XLSX/JSON/Markdown 表）。只有当数值只出现在论文正文、表格图片或图注中时，才把数值逐个抄入规格的 `data.inline`，并在每个值的 `_row` 里写明来源位置（页码、表号、行）。抄录的值必须在 `uncertainty` 中如实说明是人工转录。
2. **原论文是事实依据**。实体名称（基因、蛋白、物种、化合物、处理组）必须逐字取自源材料；不要根据领域标签补造名称或数值。源数据缺的值就留空，并在结果里说明，不要插值或猜测。
3. **确定图元映射**。每个图元必须能回答“来自哪个文件、哪一行、哪一列”：
   - 柱子高度 ← `mapping.y` 指向的列
   - 误差线上下端 ← `mapping.error`（对称）或 `error_low`/`error_high`（不对称）
   - 颜色/分组 ← `mapping.series`
   - 横轴类别 ← `mapping.x`
   - 样本量标注 ← `mapping.n`
4. **只转述，不重算**。显著性标记（`*`、`**`、`#` 等）只能从来源照录到 `stats` 里并注明出处；不要自行计算 p 值或显著性。箱线图的四分位数由脚本从源重复数据计算，报告中会标注为“由本 Skill 计算”。
5. **机制图/示意图**：用 `nodes`（实体框）、`edges`（关系箭头）、`compartments`（细胞核、细胞质等空间区域）描述。每个节点和每条边都写 `source.quote`（原文摘句）或 `source.page`，实体名称列入顶层 `entities`。

## 第 3 步：写规格文件

完整字段说明见 `references/spec_format.md`。最小规格：

```json
{
  "schema": "scifig-spec/1",
  "case_id": "取自 case.json",
  "figure_id": "fig1",
  "size_mm": [89, 60],
  "style": {"preset": "nature"},
  "legend": {"shared": true},
  "panels": [
    {"id": "a", "label": "a", "type": "bar",
     "data": {"file": "/input/data/table.csv"},
     "mapping": {"x": "组别", "y": "均值", "series": "处理", "error": "标准差", "error_type": "sd", "n": "n"},
     "order": {"x": ["野生型", "敲除型"], "series": ["溶剂对照", "化合物A"]},
     "axes": {"xlabel": "基因型", "ylabel": "相对表达量 (倍)", "ylim": [0, 3.2]}}
  ]
}
```

要点：
- `size_mm` 按目标期刊选：Nature 单栏 89 mm、双栏 183 mm；Cell 单栏 85 mm；IEEE 单栏 89 mm；中文期刊常用 80 mm。样式预设见 `references/style_presets.md`，可用 `style.overrides` 覆盖任意条目。
- 轴标签必须带单位，写成 `量 (单位)`，例如 `时间 (h)`、`浓度 (mg/kg)`；无量纲时写 `axes.dimensionless: true`。
- 横轴是分类变量时用 `order.x` 固定顺序，顺序应与来源一致。
- 需要改标签显示（例如把数据里的 `wt` 显示为 `野生型`）用 `x_labels`、`series_labels`，原始值仍保留在映射表里。
- 基因名用斜体：节点或类别标签对应的实体在 `entities` 里声明 `"style": "italic"`。
- 一张图有多个面板时用 `grid: [行, 列]`，并用 `label: "a"` 标注面板字母。

## 第 4 步：构建并阅读校验报告（每轮 1 次命令）

`build` 会在 `--out` 目录生成：

| 文件 | 内容 |
|-|-|
| `<figure_id>.svg` | 可编辑矢量图，文字保持为文本，每个图元带 `id`，`<metadata id="scifig-meta">` 内嵌图元到源数据的映射 |
| `<figure_id>.pdf` | 矢量 PDF，TrueType 字体嵌入（fonttype 42），文字可检索 |
| `<figure_id>.png`（可选 `.tiff`） | 600 dpi、RGB 位图 |
| `figure_spec.json` | 解析后的完整规格（数据文件、工作表、行、列、样式、字体） |
| `data_map.csv` | 每个图元一行：图元 id → 源文件、行号、列名、数值、误差 |
| `checks.json` | 自动校验结果 |
| `caption_draft.md` | 根据规格生成的图注草稿（标注为草稿，需核对） |
| `result.json` | 最终结构化结果，包含 `output_contract` 字段 |

终端只打印摘要；`checks: fail` 的条目和 `ERROR` 必须处理，`WARN` 需要判断是否合理。

校验器**不信任渲染时的内存数值**，而是重新读取 SVG 的几何坐标和源文件，做三件事：
1. **图 → 数据**：把每根柱子的高度、每个点的位置、误差线两端、箱体上下沿、热图色块颜色反算回数值，与源文件对应行列的数值比较（容差为坐标轴量程的 0.6%）。
2. **标注一致性**：图例条目 = 系列列表；坐标轴标签存在且带单位；刻度标签 = 类别列表；n 值出现在图上；误差线含义在图注中说明；显著性标记文字存在。
3. **可编辑性与导出规范**：SVG 中文字未被转曲；字体覆盖所有字符（无“豆腐块”）；图幅毫米尺寸正确；PDF 字体已嵌入；PNG 分辨率与色彩模式；文字未被裁切、无重叠；示意图节点位置与声明一致、节点不重叠、边连接到声明的节点且方向正确、实体名能在引用的原文中找到。

## 第 5 步：修正与迭代

- 数值不符（`data_encoding`）：说明规格里的列映射错了，或源数据在渲染后被改动，检查 `mapping` 和 `source`。
- 缺字体（`font_coverage`）：系统没有能显示这些字符的字体。优先改用输入材料中的英文标签（若来源提供），否则在 `uncertainty` 中说明哪些字符无法显示，并把 `status` 保持为 `partial`。
- 文字重叠/裁切（`text_overlap`、`text_clipped`）：加大 `size_mm`、缩短标签、设置 `axes.rot` 旋转刻度标签，或调整示意图节点坐标。
- 空值/非数值（`numeric_values`、`error_values`）：在来源中核对，不要擅自补值；在 `uncertainty` 说明被跳过的行。

**时间预算**：前 10 次请求内完成第一版规格并成功 `build`，把部分结果尽早写入 `/app/output`；之后最多 3 轮修正。每次 `build` 只需几秒。

## 第 6 步：填写 result.json 的 output_contract 字段

`build` 会读取 `case.json` 的 `output_contract`，把能自动匹配的字段（可编辑源文件、导出件、来源记录、校验、不确定性、图注等）填入 `result.json` 的 `output_contract`，并把无法匹配的字段名列入 `unfilled_contract_fields`。对未填字段，在规格里加 `result_fields`：

```json
"result_fields": {"某个契约字段名": {"value": "…", "source": "依据的文件/页码"}}
```

然后重新 `build`。`unfilled_contract_fields` 必须为空才算完成；确实无法给出的字段要写明原因，不要编造。

## 修改已有图（source-preserving edit）

需要改样式、改标签或换期刊格式时，**只改规格，不改数据映射**：复制上一次的 `figure_spec.json` 作为 `--baseline`，修改 `style`、`size_mm`、`x_labels`、`series_labels`、`axes` 等，再 `build`。报告的 `change_record` 会逐项比较修改前后每个图元的源文件、行号、列名、数值是否一致（`data_mapping_unchanged`），确保改样式没有改变数据含义。

```bash
cp /app/output/figure_spec.json /app/work/baseline.json
# 修改 /app/work/spec.json 的 style / labels / size_mm
python3 $S/scifig_build.py build --spec /app/work/spec.json --baseline /app/work/baseline.json --out /app/output --work /app/work
```

## 异常处理

| 情况 | 处理 |
|-|-|
| 找不到数据文件 | `inspect` 列出的路径为准；相对路径按规格文件所在目录、`/input` 依次查找 |
| 缺列 | 报错并列出可用列名；检查表头行（`header_row`）或列名拼写 |
| 单元格为空或非数字 | 该行跳过并在 `issues` 中逐行说明；不要补值 |
| 数值是检测限（`<0.01`） | 按限值绘制并在 `issues` 中提示 |
| 同一类别同一系列有多行 | 报 `duplicate_rows`；用 `data.filter` 或 `row_range` 选定要用的行，不要让脚本悄悄平均 |
| 中文字体缺失 | 报 `font_coverage`；改用来源提供的英文标签或如实说明 |
| 标签过长互相遮挡 | 设 `axes.rot`，或缩短 `x_labels`，或加大 `size_mm` |
| 构建失败 | `result.json` 会写出 `status: failed`、出错阶段和错误信息；修正后重跑 |
| 只拿到位图、没有源数据 | 如实说明“无法从位图回溯源数据”，不要臆造数值 |

## 适用范围与限制

- 适用：柱状图、分组/堆叠柱状图、横条图、折线图、误差带、散点图、箱线图、热图、多面板组合，以及由实体和关系描述的机制示意图/流程图。
- 不做：统计检验与显著性计算、实验设计、三维图、地图、位图描摹。
- 箱线图统计量与可选的趋势线由脚本从源数据计算，报告中会明确标注；其余数值全部来自源数据。
- 期刊预设是公开投稿要求的近似汇总，投稿前请核对期刊最新指南。

更多说明见 `README.md`、`references/` 目录和 `examples/` 目录（示例均为虚构数据，已明确标注为示例）。
