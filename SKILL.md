---
name: scifig-source-bound-figure
description: 科研数据图表生成与编辑。从源数据表、统计结果或原论文材料出发，生成柱状图/折线图/散点图/箱线图/热图/机制示意图，按期刊样式预设调样式，自动校验图元与源数据是否一致、图例与标注是否齐备；也能对已有的 SVG 只改样式不改内容。交付可编辑 SVG、嵌入字体的 PDF、高分辨率 PNG 和图元到源数据行的映射表。当任务要求“根据数据/表格/论文画图”“重绘某图”“修改已有图的样式或期刊格式”“检查图例、坐标轴、单位、误差线”“需要可编辑的矢量图或源文件”时使用。不负责统计方法选择与显著性计算。
---

# scifig：源数据可追溯的科研图稿

**一句话流程**：`inspect` 勘察输入 → 按任务类型选一条路径（见下表）→ `build` 出图并自动校验 → 按报告改规格，最多 3 轮 → 确认 `result.json` 完整后结束。

本 Skill 的目录记为 `$SKILL_DIR`（即本 `SKILL.md` 所在目录；评测环境中通常是 `/skills/weekly-skill`）。下文 `$SKILL_DIR` 请替换为实际路径。

| 任务类型 | 路径 |
|-|-|
| A. 根据数据表画图或调样式 | `draft` 自动生成规格 → 对照任务改标签、单位、图型 → `build` |
| B. 修改一张已有的图（给了 SVG） | `restyle`：只改字体、线宽、配色、尺寸、背景，文字和图形位置保持不变 |
| C. 根据论文画机制图/流程图 | `extract` 把 PDF 转成带页码的文本 → 从原文摘出实体和关系写入规格 → `build`（坐标可自动布局） |

```bash
S="$SKILL_DIR/scripts"
python3 $S/scifig_build.py inspect  --input /input --out /app/work/inspect.json
python3 $S/scifig_build.py extract  --input /input --out /app/work/extracted        # 输入含 PDF/DOCX/XLSX 时
python3 $S/scifig_build.py draft    --data /input/data/table.csv --task /input/task.md --out /app/work/spec.json
python3 $S/scifig_build.py build    --spec /app/work/spec.json --case /input/case.json --out /app/output --work /app/work
python3 $S/scifig_build.py restyle  --svg /input/fig.svg --preset nature --width-mm 183 --out /app/output
python3 $S/scifig_build.py audit    --svg /input/existing.svg --out /app/work/audit.json
```

依赖：Python 3.8+、numpy、matplotlib（≥3.5）；可选 openpyxl（读 .xlsx）、PyMuPDF（读 PDF、检查 PDF 字体）、Pillow（检查位图）、Chromium/cairosvg/rsvg-convert（为 `restyle` 生成 PNG）。缺可选依赖时会降级并在报告中说明，不中断出图。先运行 `inspect`，它会报告 matplotlib 是否可用。

## 第 1 步：勘察输入（1 次命令）

运行 `inspect`，然后**完整阅读 `task.md` 和 `case.json` 里的任务原文**，确认四件事：要画什么、数据或原图在哪个文件、目标期刊或尺寸和配色要求、`output_contract` 要哪些字段。`inspect` 会列出每个表格的列名和取值、PDF 页数、SVG 中的文字，以及可用的中文字体。

输入里有 PDF 时再运行 `extract`：每个 PDF 转成一个带 `=== page N ===` 标记的文本文件，并列出 “Figure 3 / 图 3 / Table 1” 这类图表题注所在的页码。先读题注和对应段落，再找数值，不要凭领域常识补内容。

## 第 2 步 A：根据数据表出图

1. **先让脚本起草规格**（1 次命令）：

   ```bash
   python3 $S/scifig_build.py draft --data /input/data/table.csv --task /input/task.md --out /app/work/spec.json
   ```

   `draft` 会判断表格是“长表”还是“宽表”，挑出类别列、数值列、分组列、误差列和样本量列，并从任务原文里读取图型、期刊、图幅宽度、色盲友好配色等提示。终端会打印它的判断和理由。
2. **核对 `draft` 的判断**。它只是起点：打开 `spec.json`，按任务原文改正图型（`type`）、列映射（`mapping`）、轴标签（必须写成 `量 (单位)`）、类别顺序（`order`）和尺寸。`_draft.notes` 列出了需要确认的地方。
3. **手工写规格**的情况：多面板组合、数值只出现在论文正文或图注中（用 `data.inline`，每个值写明来源位置）、需要显著性标记或自由标注时。完整字段见 `references/spec_format.md`。
4. **源数据与图元的对应**：柱子高度 ← `mapping.y`；误差线 ← `mapping.error`（对称）或 `error_low`/`error_high`；分组与颜色 ← `mapping.series`；横轴类别 ← `mapping.x`；样本量 ← `mapping.n`。每个图元都必须能回答“来自哪个文件、哪一行、哪一列”。
5. **只转述，不重算**。显著性标记（`*`、`**`、`#`）只能从来源照录到 `stats` 并注明出处；不要自己计算 p 值。源数据缺的值留空并在结果中说明，不要插值。

## 第 2 步 B：修改已有的图

- **给了 SVG 源文件**：用 `restyle`。它会读取原 SVG，只修改字体及字号、线宽、填充配色、画布尺寸、背景透明和标题，并在修改前后逐一比对所有文字字符串和所有路径、坐标，任何一项变化都会报 `fail`。

  ```bash
  python3 $S/scifig_build.py restyle --svg /input/fig.svg --out /app/output \
      --preset nature --width-mm 183 --palette okabe-ito --transparent
  ```

  `--preset` 会套用该期刊的字体和字号；`--font-scale 1.2`、`--stroke-scale 1.1` 可单独缩放；不给 `--transparent` 时保留白底。PNG 预览由 Chromium、cairosvg 或 rsvg-convert 生成，环境里都没有时报告会如实说明，请打开 SVG 自行导出。
- **给的是绘图脚本或规格**（.py、spec.json、figure_spec.json）：直接改脚本或规格里的样式参数后重跑，并用 `--baseline 旧的 figure_spec.json` 重新 `build`，报告会逐图元证明数据映射没有变。
- **只给了位图**（PNG/TIFF/JPG）：位图无法在不破坏内容的前提下改样式。回到源数据用路径 A 重建，并在结果的 `uncertainty` 中说明“原图为位图，按源数据重绘”；没有源数据时如实说明无法完成，不要在位图上涂改。
- 需要先了解一张已有 SVG 里有哪些文字时，用 `audit`。

## 第 2 步 C：机制图、流程图、通路图

1. 在 `extract` 生成的文本中找到相关段落，逐字摘出实体名称（基因、蛋白、化合物、细胞、过程）和它们之间的关系（激活、抑制、转运、结合）。每个节点和每条边都要写 `source.quote`（原文摘句）和 `source.page`。
2. 写进规格的 `nodes`、`edges`、`compartments`（细胞核、细胞质等空间区域），实体名称同时列入顶层 `entities`，基因名标 `"style": "italic"`。
3. **不需要自己算坐标**。节点不写 `x`/`y` 时，`build` 会按关系自动分层排布（默认从左到右，`"layout": {"direction": "tb"}` 为从上到下），区室自动包住其中的节点，构成环路的反馈边自动画成弧线。需要精确摆放时再给坐标（0–100）。
4. 写了坐标时校验器会核对：节点位置与声明一致、节点不重叠、声明了 `in` 的节点落在对应区室内、每条边从源节点出发指向目标节点、实体名能在引用的原文中找到。

## 第 3 步：构建并阅读校验报告

`build` 在 `--out` 目录生成：

| 文件 | 内容 |
|-|-|
| `<figure_id>.svg` | 可编辑矢量图，文字保持为文本，每个图元带 `id`，内嵌图元到源数据的映射 |
| `<figure_id>.pdf` | 矢量 PDF，TrueType 字体嵌入，文字可检索 |
| `<figure_id>.png`（可选 `.tiff`） | 600 dpi、RGB 位图 |
| `figure_spec.json` | 解析后的完整规格（数据文件、行、列、样式、字体、自动布局结果） |
| `data_map.csv` | 每个图元一行：图元 id → 源文件、行号、列名、数值、误差 |
| `checks.json` | 自动校验结果 |
| `caption_draft.md` | 图注草稿（标注为草稿，需核对） |
| `result.json` | 最终结构化结果，包含 `output_contract` 字段 |

校验器不信任渲染时的内存数值，而是重新读取 SVG 的几何坐标和源文件，反算柱高、点位、误差线、箱体、色块颜色，与源文件对应行列比较（容差为坐标轴量程的 0.6%）；同时检查图例、轴标签单位、类别标签、样本量、误差线含义、文字是否被转曲或裁切重叠、字体是否覆盖所有字符、示意图的空间关系。

## 第 4 步：修正与迭代

- 数值不符（`data_encoding`）：列映射写错，或源数据在渲染后被改动。
- 轴标签缺单位（`units`）：把标签写成 `量 (单位)`；确实无量纲时设 `axes.dimensionless: true`。
- 缺字体（`font_coverage`）：系统没有能显示这些字符的字体。改用来源提供的英文标签，否则在 `uncertainty` 中说明，`status` 保持 `partial`。
- 文字重叠或裁切（`text_overlap`、`text_clipped`）：加大 `size_mm`、缩短标签、设置 `axes.rot`；示意图可调整节点或改自动布局方向。
- 空值或非数值行（`numeric_values`）：该行被跳过并逐行列出。在来源中核对，不要补值。
- 标注遮挡、图例错位：用 `legend.loc`、`legend.ncol` 调整。

**时间预算**：前 10 次请求内完成第一版并成功 `build`，让 `/app/output` 尽早有可交付的图；之后最多 3 轮修正。每次 `build` 只需几秒。

## 第 5 步：确认 result.json

`build` 和 `restyle` 都会读取 `case.json` 的 `output_contract`，按字段名把结果填入 `output_contract`。有对应产物的字段直接给出文件路径或内容；没有专门产物的字段标为 `see_result` 并指向本结果中的图件、可编辑源文件、数据映射、校验和不确定项，不会编造值。

- `status` 为 `complete`：所有校验通过，没有无法显示的字符。
- `status` 为 `partial`：缺少字体或有未通过的校验。`issues` 和 `uncertainty` 写明了原因和影响范围；能修的回到第 4 步。
- `output_contract` 里某个字段需要专门的文字说明时，在规格里加 `result_fields`：`{"字段名": {"value": "…", "source": "依据的文件/页码"}}`，然后重新 `build`。

## 修改已有图稿并保持数据不变（source-preserving edit）

改样式、标签或期刊格式时只改规格，不改数据映射：把上一次的 `figure_spec.json` 作为 `--baseline`，修改 `style`、`size_mm`、`x_labels`、`series_labels`、`axes`，再 `build`。`change_record` 会逐图元比较修改前后的源文件、行号、列名、数值（`data_mapping_unchanged`）。

```bash
cp /app/output/figure_spec.json /app/work/baseline.json
# 修改 /app/work/spec.json 的 style / labels / size_mm
python3 $S/scifig_build.py build --spec /app/work/spec.json --baseline /app/work/baseline.json --out /app/output --work /app/work
```

## 异常处理

| 情况 | 处理 |
|-|-|
| 找不到数据文件 | 以 `inspect` 列出的路径为准；相对路径按规格文件所在目录、`/input` 依次查找 |
| `draft` 判断错图型或列 | 用 `--type`、`--x`、`--y`、`--series`、`--error` 指定，或直接改 `spec.json` |
| 缺列 | 报错并列出可用列名；检查表头行（`header_row`）或列名拼写 |
| 单元格为空或非数字 | 该行跳过并在 `issues` 中逐行说明；不要补值 |
| 数值是检测限（`<0.01`） | 按限值绘制并在 `issues` 中提示 |
| 同一类别同一系列有多行 | 报 `duplicate_rows`；用 `data.filter` 或 `row_range` 选定要用的行 |
| 中文字体缺失 | 报 `font_coverage`；改用来源提供的英文标签或如实说明 |
| 标签过长互相遮挡 | 设 `axes.rot`，或缩短 `x_labels`，或加大 `size_mm` |
| matplotlib 未安装 | `inspect` 会提示；可安装时执行 `pip install matplotlib numpy`，否则如实报告无法出图 |
| 待改的图不是 SVG（位图）或 SVG 不是合法 XML | `restyle` 会明确报错；回到源数据重建或如实说明 |
| 构建失败 | `result.json` 写出 `status: failed`、出错阶段和错误信息；修正后重跑 |

## 适用范围与限制

- 适用：柱状图、分组/堆叠柱状图、横条图、折线图、误差带、散点图、箱线图、热图、多面板组合，机制示意图/流程图，以及对已有 SVG 的样式修改。
- 不做：统计检验与显著性计算、实验设计、三维图、地图、位图描摹。
- 箱线图统计量由脚本从源数据计算，报告中会明确标注；其余数值全部来自源数据。
- `restyle` 不重新排版：放大字号后请在 PNG 或浏览器中查看一次是否重叠。
- 期刊预设是公开投稿要求的近似汇总，投稿前请核对期刊最新指南。

更多说明见 `README.md`、`references/` 目录和 `examples/` 目录（示例均为虚构数据，已明确标注为示例）。
