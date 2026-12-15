# 图表规格（spec.json）字段说明

规格是整张图的唯一事实来源：它声明每个图元来自哪个文件、哪一行、哪一列，以及图面如何呈现。脚本只按规格绘制，校验器再从导出的 SVG 反算数值与源文件比对。

所有路径可以是绝对路径（评测环境中如 `/input/data/x.csv`）或相对于规格文件所在目录的路径；找不到时依次在规格目录、`/input` 中按文件名查找。

## 顶层字段

| 字段 | 必需 | 说明 |
|-|-|-|
| `schema` | 是 | 固定为 `scifig-spec/1` |
| `case_id` | 是 | 取自 `case.json` 的案例标识，写入 `result.json` |
| `figure_id` | 是 | 图的标识，用作输出文件名（只用字母、数字、下划线） |
| `figure_number` | 否 | 图号，例如 `"3"`，用于图注草稿 |
| `title` | 否 | 图的总标题（显示在图上方；期刊正式图通常不写标题而写入图注） |
| `watermark` | 否 | 右下角水印文字。示例图必须写 `示例 EXAMPLE` |
| `language` | 否 | `zh` 或 `en`，决定图注草稿语言；缺省时按标签是否含中文判断 |
| `size_mm` | 是 | `[宽, 高]`，单位毫米，须与目标期刊版面一致 |
| `grid` | 否 | `[行数, 列数]`；缺省按面板数量自动排布（1→1×1，2→1×2，3→1×3，4→2×2，5–6→2×3） |
| `style` | 否 | `{"preset": "nature", "overrides": {...}}`，见 `style_presets.md` |
| `legend` | 否 | `{"shared": true, "title": "..."}`：所有面板共用一个图例 |
| `panels` | 是 | 面板数组，见下文 |
| `entities` | 否 | 图中科学实体数组，见“实体声明” |
| `stats` 见面板 | — | 显著性标记写在面板内 |
| `result_fields` | 否 | 为 `output_contract` 中无法自动填充的字段提供取值 |
| `export` | 否 | `{"formats": ["svg", "pdf", "png", "tiff"]}` |
| `keep_previous_spec` | 否 | `true` 时把本次规格保存为 `figure_spec.previous.json`，供下一次修改时作为基线 |

## 面板（panels[]）

| 字段 | 必需 | 说明 |
|-|-|-|
| `id` | 是 | 面板标识，用于图元 id 前缀 |
| `label` | 否 | 面板字母（如 `"a"`），以粗体显示在标题位置 |
| `type` | 是 | `bar`、`barh`、`line`、`dot`、`scatter`、`box`、`heatmap`、`schematic` |
| `data` | 图表类必需 | 数据来源，见“数据来源” |
| `mapping` | 图表类必需 | 列到图元的映射，见“映射” |
| `order` | 否 | `{"x": [...], "series": [...]}` 指定类别与系列的显示顺序 |
| `x_labels` | 否 | `{原始值: 显示值}`，只改显示，不改映射 |
| `series_labels` | 否 | 同上，作用于系列名 |
| `column_labels` | 否 | 热图列名显示映射 |
| `series_name` | 否 | 没有系列列时该面板系列的名称，缺省为 `data` |
| `axes` | 否 | 坐标轴设置，见“坐标轴” |
| `stats` | 否 | 显著性标记数组，见“显著性标记” |
| `annotations` | 否 | 自由文字标注 `{"x", "y", "text", "ha", "va", "source"}`（数据坐标） |
| `legend` | 否 | `{"loc": "upper right", "ncol": 2, "hide": false, "title": "..."}` |
| `compartments` | 示意图 | 空间区域数组 |
| `layout` | 否 | 示意图自动布局：`{"direction": "lr"}`（默认，从左到右）或 `"tb"`（从上到下）；`"manual"` 关闭自动布局 |
| `nodes` | 示意图 | 实体节点数组 |
| `edges` | 示意图 | 关系数组 |

## 数据来源（data）

| 字段 | 说明 |
|-|-|
| `file` | 表格文件路径（`.csv`、`.tsv`、`.txt`、`.xlsx`、`.xlsm`、`.json`、`.md` 表格） |
| `sheet` | 工作表名或序号（仅 xlsx） |
| `header_row` | 表头所在行，从 0 开始，缺省 0 |
| `format` | `long`（一列取值 + 一列分组）或 `wide`（首列为类别，其余列为系列）；缺省可自动判断 |
| `filter` | `{"column": "列名", "equals": "值"}` 或 `{"column": "列名", "in": ["值1", "值2"]}` 或 `not_in` |
| `row_range` | `[起始行, 结束行]`，数据行下标（从 0 开始，含端点），对应映射表中的 `source_row` |
| `inline` | 行对象数组，用于数值只存在于论文正文、表图或图注中的情况。每行用 `_row` 写明来源位置，例如 `"p.5 Table 1 row 2"` |
| `matrix` | 热图矩阵：`{"rows": [...行标签], "columns": [...列标签], "values": [[...], ...]}` |

编码：CSV 自动尝试 UTF-8、GB18030 等编码；分隔符自动识别（逗号、制表符、分号、竖线）。

## 映射（mapping）

### bar / barh（柱状图、横条图）
| 字段 | 说明 |
|-|-|
| `x` | 类别列（分类轴） |
| `y` | 数值列，决定柱长 |
| `series` | 分组列（可选）；多个系列自动分组 |
| `stack` | `true` 时堆叠 |
| `error` | 误差列（对称），或直接写常数如 `0.2` |
| `error_low` / `error_high` | 不对称误差列 |
| `error_type` | `sd`、`se`、`ci95`、`range`，写入图注草稿 |
| `n` | 样本量列，显示在横轴下方 |
| `value_labels` | `true` 时在柱顶标数值 |
| `group_width` / `bar_width` | 每组总宽（缺省 0.8）与柱宽比例（缺省 0.9） |

### line / dot（折线图、点图）
`x`（数值列或类别列）、`y`、`series`、`error`/`error_low`/`error_high`、`error_type`、`error_style`（`bar` 误差线或 `band` 误差带）、`n`。

### scatter（散点图）
`x`、`y`（均为数值列）、`series`（可选）、`size: {"column": "...", "min_size": 2, "max_size": 12}`、`color: {"column": "...", "label": "...", "cmap": "...", "symmetric": true}`、`trendline: true`（最小二乘趋势线，由脚本计算并在报告中标注）。

### box（箱线图）
`x`（分组列）、`y`（单个观测值列，每个重复一行）、`series`（可选）、`whis`（缺省 1.5）、`fliers`（缺省 `true`）。四分位数与须线由脚本从源重复值计算。

### heatmap（热图）
`row`（行标签列）、`columns`（列名数组，缺省为除行标签外的全部列）、`cmap`、`vmin`/`vmax`、`symmetric`（`true` 时以 0 为中心对称）、`annotate`（缺省 `true`，格内标数值）。

## 坐标轴（axes）

| 字段 | 说明 |
|-|-|
| `xlabel` / `ylabel` | 轴标签，必须写成 `量 (单位)`，如 `时间 (h)` |
| `clabel` | 热图色条标签 |
| `title` | 面板标题（与 `label` 合并显示在标题位置） |
| `xlim` / `ylim` | 坐标范围，如 `[0, 3.2]` |
| `xscale` / `yscale` | `linear` 或 `log` |
| `xticks` / `yticks` | 指定刻度位置 |
| `rot` | 刻度标签旋转角度，如 `30` 或 `90` |
| `grid` | `x`、`y` 或 `both` |
| `spine_top` / `spine_right` | 是否显示上、右边框，缺省 `false` |
| `dimensionless` | `true` 表示纵轴无量纲，跳过单位检查 |
| `value_format` | 数值标签格式，如 `"%.1f"` |

## 显著性标记（stats[]）

`{"x": ["类别1", "类别2"], "series": "系列名（可选）", "y": 3.0, "text": "**", "source": {"note": "来源：p.6 Fig.3", "page": 6}}`

标记只从来源照录，脚本不计算 p 值；`source` 必填。

## 实体声明（entities[]）

`{"name": "TP53", "kind": "gene", "style": "italic", "source": {"file": "/input/paper.pdf", "page": 3, "quote": "TP53 encodes the tumour suppressor p53"}, "confirmed_by_agent": false}`

- `kind`：`gene`、`protein`、`compound`、`process`、`cell`、`tissue`、`condition`、`other`
- `style: italic` 用于基因名，校验器会检查图中该名称是否为斜体
- 校验器会在 `source.file` 提取的文本或 `source.quote` 中逐字查找实体名；找不到时给出警告，需核对拼写或页码，确认无误后设 `confirmed_by_agent: true`

## 示意图

坐标使用 0–100 的相对坐标，原点在左上角，y 向下。

```json
"compartments": [{"id": "nuc", "label": "细胞核", "x": 5, "y": 8, "w": 55, "h": 84}],
"nodes": [{"id": "tp53", "label": "TP53", "kind": "gene", "style": "italic", "x": 15, "y": 25, "w": 30, "h": 12, "in": "nuc", "source": {"quote": "..."}}],
"edges": [{"from": "tp53", "to": "p53", "kind": "converts", "label": "转录翻译", "rad": 0, "label_dx": 0, "label_dy": -1.5, "source": {"quote": "..."}}]
```

- 节点 `kind` 决定配色：`protein` 蓝、`gene` 绿、`compound` 橙、`process` 灰、`cell` 紫、`tissue` 粉、`condition` 黄；可用 `color` 覆盖
- 边 `kind`：`activates`/`induces`/`converts`/`translocates`/`secreted`（箭头 `→`）、`inhibits`/`represses`（抑制符 `⊣`）、`binds`/`associates`/`line`（无箭头连线）
- `rad` 为连线弯曲度；`label_dx`、`label_dy` 微调边标签位置以避免遮挡

## 图元 id 约定

| 图元 | id | 含义 |
|-|-|-|
| 坐标轴 | `ax-<面板>` | 面板坐标区 |
| 柱 | `mk-<面板>-<系列序号>-<类别序号>` | 第 j 个系列、第 i 个类别 |
| 误差线 | `eb-<面板>-<j>-<i>` | 对应柱/点的误差线 |
| 数值标签 | `vl-<面板>-<j>-<i>` | 柱顶数值 |
| 样本量 | `nl-<面板>-<i>` | 类别 i 的 n |
| 折线 / 误差带 | `ln-<面板>-<j>` / `bd-<面板>-<j>` | 系列折线与误差带 |
| 箱体 / 中位线 / 须 / 离群点 | `bx-` / `md-` / `wh-` / `fl-<面板>-<j>-<i>` | 箱线图各部分 |
| 热图色块 / 格内数值 | `hv-<面板>-<行>-<列>` / `ht-...` | 单元格 |
| 显著性 | `st-<面板>-<序号>` | 括号线与标记 |
| 示意图 | `cp-` 区室、`nd-` 节点、`ed-` 边 | `cp/nd/ed-<面板>-<序号>` |

导出的 SVG 中同名 `id` 的分组就是该图元，`<metadata id="scifig-meta">` 内嵌完整映射表。

## result.json 结构

| 字段 | 内容 |
|-|-|
| `schema`、`case_id`、`figure_id` | 标识 |
| `status` | `complete`（没有错误级问题）、`partial`（缺字体或有校验失败；被跳过的数据行作为警告列在 `issues` 中）、`failed`（构建中断） |
| `stage` | 结束时所在的阶段：`loading`、`preparing data`、`drawing`、`exporting`、`verifying`、`done` |
| `editable_source_file` | SVG、解析后的规格、数据映射表及其 sha256 |
| `export_files` | 每个导出件的格式、尺寸、分辨率、字体嵌入、色彩模式、sha256 |
| `provenance` | 源文件列表（路径、sha256、工作表、表头行、使用行数）、样式预设、字体、软件版本、重跑命令 |
| `change_record` | 首次构建记录，或与基线比较后的“保持数据映射的修改”记录 |
| `checks` | 全部校验项及汇总 |
| `issues` | 数据与排版问题（`error` / `warn`） |
| `uncertainty` | 不确定项：人工转录的数值、脚本计算的统计量、字体限制等 |
| `output_contract` | 按案例 `output_contract` 的字段名逐项填写的值 |
| `unfilled_contract_fields` | 未能填写、需在规格 `result_fields` 中补充的字段 |
| `caption_draft` | 图注草稿文件名 |

## 自动布局（示意图）

节点和区室没有写 `x`、`y` 时，`build` 会自动排布：

- 按关系给节点分层：某节点的层号 = 它所有上游节点的最大层号 + 1，所以每条向前的箭头方向一致。构成环路的返回边先被识别出来，不参与分层，并自动画成弧线（`rad`）。
- 节点大小按文字长度以毫米计算，长标签自动折行；每层的节点在该层内垂直居中，同一区室的节点相邻。
- 声明了 `in` 的节点所在的区室自动扩展到包住这些节点。
- 边的标签默认放在线的下方；返回边的标签放在弧线附近，也可用 `label_pos: [x, y]` 指定。

结果写回 `figure_spec.json` 的 `panels[].nodes`、`compartments` 和 `layout`。需要精确控制时直接给坐标（0–100），校验器会按给定坐标核对。

## 草稿与改样式命令的输出

- `draft` 生成的规格多一个 `_draft` 对象，记录数据文件、判断出的图型、判断理由和从任务原文读到的提示。`build` 会忽略它。
- `restyle` 的 `result.json` 中 `change_record[0].changed` 列出实际改动的项：`size_mm`、`font_scale`、`font_family`、`fill_colours`、`background`、`stroke_widths_changed`；`checks` 中 `text_preserved` 和 `geometry_preserved` 证明文字与图形位置未变。
