# bazi-skill · 子平八字排盘与命理推断

给 AI 编码助手（Claude Code 等）用的子平八字技能：硬计算（排盘）交给 Python 引擎，软判断（断命）按方法论走，两者在输出里分开讲。覆盖四柱、大运、流年、旺衰、用神、神煞、反推时辰、合婚与择日。

入口是 [SKILL.md](SKILL.md)，仓库内容就是这个技能目录本身。

## 目录

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 技能入口：五步工作流、红线、展示路由、断命输出纪律 |
| `scripts/paipan.py` | 排盘引擎：四柱、大运、十神、藏干、纳音、空亡、胎元/命宫/身宫（历法部分用 `lunar_python`）；自实现神煞、十二长生显式表、真太阳时（含 1986–1991 夏令时告警）、时段跨时辰扫描、双向旺衰量化、调候提示 |
| `scripts/liunian.py` | 流年作用关系：岁运并临、天克地冲、空亡填实/冲空、三会/三合/三刑/伏吟/自刑，按 `[极强]/[强]/[辅]` 分级 |
| `scripts/render_txt.py` | 纯文本排盘骨架报告生成器 |
| `scripts/render_html.py` | 离线单页 HTML 看板与完整报告生成器（零外部依赖）：不传 `--analysis` 出硬数据三表看板；传 `--analysis <json>` 拼出硬排盘三表 + 六大软判断板块的完整报告，按四个标签页分层（一眼看懂 / 未来节奏 / 生活与合盘 / 对账与原盘），标准 WAI-ARIA 标签页（键盘左右键切换与读屏播报），内置深色模式切换、「一键复制纯文本」与「打印/存PDF」 |
| `references/html_analysis_schema.json` | `render_html.py --analysis` 的软判断 JSON 结构模板（大白话总览与当前阶段、八步大运曲线标签、分项推演、历史校验、预测与防护清单、合盘对照、日常补益） |
| `scripts/selftest.py` | 验收闸门：13 组自检，改了 `scripts/` 必须跑，退出码 0 才可用 |
| `references/规则手册.md` | 干支、合冲刑害、十神、长生、神煞等硬规则与查表 |
| `references/判断方法论.md` | 旺衰、格局、用神、调候、应期与「事件类型优先」核对路径 |
| `references/已知坑.md` | 实际排错记录（阴干长生、神煞两套查法、真太阳时抵消等） |
| `references/引擎能力边界.md` | 哪些能算、哪些必须人工判断、环境依赖 |
| `data/案例档案.md` | 命盘验证档案的空白模板 |
| `data/事件类型验证索引.md` | 事件类型五级验证索引模板（含假阳性记录规则） |

## 快速开始

需要 Python 3.10+，先装依赖（只有一个）：

```powershell
pip install -r requirements.txt      # lunar-python==1.4.8
python -X utf8 scripts/selftest.py   # 必须退出码 0
```

排盘：

```powershell
python -X utf8 scripts/paipan.py --date 1992-05-20 --time 10:30 --place 北京 --sex 1 --name 示例男命
python -X utf8 scripts/paipan.py --date 1995-08-12 --time-range 13:00-14:00 --place 上海 --sex 0
```

生成报告 / 看板：

```powershell
python -X utf8 scripts/render_txt.py  --date 1992-05-20 --time 10:30 --place 北京 --sex 1 --name 示例男命 --years 2025-2038 --out report.txt
python -X utf8 scripts/render_html.py --date 1992-05-20 --time 10:30 --place 北京 --sex 1 --name 示例男命 --years 2025-2038 --out demo.html
```

完整可视化报告：按 `references/html_analysis_schema.json` 写好软判断 JSON，再传给 `--analysis`：

```powershell
python -X utf8 scripts/render_html.py --date 1992-05-20 --time 10:30 --place 北京 --sex 1 --name 示例男命 --years 2025-2038 --analysis analysis.json --out report.html
```

参数要点：`sex` 1 男 / 0 女；`place` 自动查内置城市经度，`--lon` 显式覆盖；`sect` 1 子初换日（默认）/ 2 子正换日；`tz` 标准时区默认 8.0；`dst` 夏令时；`--lunar` / `--leap` 农历与闰月。`sxtwl` 在 Python 3.12 没有 wheel，别试。

## 安装为技能

把整个目录放到 `~/.claude/skills/子平八字/`（或 Codex / Gemini CLI 对应的 skills 目录），`SKILL.md` 的 frontmatter 已声明名称与描述。

## 相关

- [ai-ui-design-skill](https://github.com/Lanren152/ai-ui-design-skill) —— AI 界面规则库、设计系统预设与审阅脚本。
- [autonomous-ui-dev-ship](https://github.com/Lanren152/autonomous-ui-dev-ship) —— 通用研发与界面交付闭环技能。

## 许可

仓库未附开源许可证文件。
