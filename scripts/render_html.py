# -*- coding: utf-8 -*-
"""
子平八字离线单页 HTML 看板生成器  render_html.py
================================================
严格复用 paipan.py 与 liunian.py 的计算结果（单一事实源，零重复算法、零外部 CDN）。

用法示例:
  python -X utf8 render_html.py --date 1992-05-20 --time 10:30 --place 北京 --sex 1 --name 示例男命 --years 2025-2038 --out demo.html
"""
import argparse
import datetime
import html
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from paipan import (
    GAN, ZHI, WX_GAN, WX_ZHI,
    SHENSHA_NOTE,
    paipan, paipan_lunar, shensha, changsheng, sizhu_month,
)
from liunian import analyze, calc_shishen


WX_COLORS = {
    "木": "#2f7d4a",
    "火": "#c94a38",
    "土": "#a67536",
    "金": "#7a869a",
    "水": "#2a6ea6",
}


def _esc(val):
    return html.escape(str(val), quote=True)


def _badge_class(rel_text):
    if rel_text.startswith("[极强]"):
        return "badge-critical"
    if rel_text.startswith("[强]"):
        if "三会" in rel_text or "三合" in rel_text:
            return "badge-combo"
        if "冲" in rel_text or "三刑全" in rel_text:
            return "badge-clash"
        return "badge-strong"
    if "伏吟" in rel_text or "自刑" in rel_text:
        return "badge-fuyin"
    if "刑" in rel_text or "害" in rel_text or "破" in rel_text:
        return "badge-harm"
    if "合" in rel_text:
        return "badge-he"
    return "badge-neutral"


def _render_badges(relations):
    if not relations:
        return '<span class="muted">无明显冲合</span>'
    parts = []
    for r in relations:
        cls = _badge_class(r)
        parts.append(f'<span class="badge {cls}">{_esc(r)}</span>')
    return " ".join(parts)


def _wx_pill(ch, is_gan=True):
    wx = WX_GAN[ch] if is_gan else WX_ZHI[ch]
    color = WX_COLORS[wx]
    return f'<span class="gz-char" style="color:{color}">{_esc(ch)}</span>'


def build_html(
    y, mo, d, hh, mi,
    sex=1, lon=None, name="未命名", place="",
    years=None, tz=8.0, dst=False, sect=1,
    is_lunar=False, leap=False,
):
    if is_lunar:
        res = paipan_lunar(
            y, mo, d, hh, mi, leap=leap,
            sex=sex, lon=lon, name=name, place=place, tz=tz, dst=dst, sect=sect, quiet=True,
        )
    else:
        res = paipan(
            y, mo, d, hh, mi,
            sex=sex, lon=lon, name=name, place=place, tz=tz, dst=dst, sect=sect, quiet=True,
        )

    pillars = res["pillars"]
    gans = res["gans"]
    zhis = res["zhis"]
    canggan = res["canggan"]
    shishen = res["shishen"]
    ss_zhi = res["ss_zhi"]
    nayin = res["nayin"]
    dishi = res["dishi"]
    xunkong = res["xunkong"]
    day_xunkong = xunkong[2]
    total = res["wangshuai_total"]
    ws_detail = res["wangshuai_detail"]
    wx_cnt = res["wx_counts"]
    tiaohou = res["tiaohou"]
    dst_warning = res["dst_warning"]
    lon_used = res["lon_used"]
    notes = res["notes"]
    ec = res["ec"]
    lunar = res["lunar"]
    rigan = gans[2]

    max_wx = max(wx_cnt.values()) or 1

    # 神煞
    ss_map = shensha(rigan, zhis[2], zhis[0], zhis)
    ss_html = "".join(
        f'<span class="ss-item"><strong>{_esc(k)}</strong>：{_esc("、".join(v))}</span>'
        for k, v in ss_map.items()
    ) or '<span class="muted">无常用神煞</span>'

    # 旺衰条（范围映射 -60 ~ +80 到 0% ~ 100%）
    verdict = "偏旺" if total > 15 else ("偏弱" if total < -15 else "中和")
    verdict_cls = "tag-strong" if total > 15 else ("tag-weak" if total < -15 else "tag-mid")
    pct = max(2.0, min(98.0, (total + 60.0) / 140.0 * 100.0))
    zero_pct = 60.0 / 140.0 * 100.0

    # 大运与交运日期
    yun = ec.getYun(sex)
    start_solar = yun.getStartSolar()
    qiyun_str = f"{yun.getStartYear()}年{yun.getStartMonth()}月{yun.getStartDay()}天（首次交运 {start_solar.toYmd()}）"
    qiyun_month = start_solar.getMonth()
    dy_list = yun.getDaYun()[1:9]
    cur_year = datetime.date.today().year

    if years is None:
        y_start, y_end = cur_year - 1, cur_year + 12
    else:
        y_start, y_end = years

    birth_solar_year = res["calc_dt"].year

    # Table 1: 四柱排盘表
    col_names = ["年柱", "月柱", "日柱", "时柱"]
    pillar_rows = []
    for i in range(4):
        cg_pairs = " / ".join(f"{g}({s})" for g, s in zip(canggan[i], ss_zhi[i]))
        role_tag = '<span class="day-badge">日主</span>' if i == 2 else _esc(shishen[i])
        pillar_rows.append(
            f"<tr>"
            f"<td><strong>{col_names[i]}</strong></td>"
            f'<td class="gz-cell">{_wx_pill(gans[i], True)}{_wx_pill(zhis[i], False)}</td>'
            f"<td>{role_tag}</td>"
            f"<td>{_esc(cg_pairs)}</td>"
            f"<td>{_esc(nayin[i])}</td>"
            f"<td>{_esc(dishi[i])}</td>"
            f"<td>{_esc(xunkong[i])}</td>"
            f"</tr>"
        )

    # Table 2: 大运总览表
    dy_rows = []
    for idx, dy in enumerate(dy_list, 1):
        sy_dy = dy.getStartYear()
        ey_dy = dy.getEndYear()
        age_dy = dy.getStartAge()
        gz_dy = dy.getGanZhi()
        ss_dy = calc_shishen(rigan, gz_dy[0])
        dy_rel = analyze(pillars, None, gz_dy, quiet=True, xunkong=day_xunkong)["relations"]
        dy_rel_clean = [r.replace("流年", "大运") for r in dy_rel]
        is_cur_dy = (sy_dy <= cur_year <= ey_dy)
        tr_cls = ' class="row-current"' if is_cur_dy else ""
        cur_pill = ' <span class="now-pill">当前</span>' if is_cur_dy else ""
        span_str = f"{sy_dy}.{qiyun_month:02d} – {ey_dy + 1}.{qiyun_month:02d}"
        dy_rows.append(
            f"<tr{tr_cls}>"
            f"<td>{idx}</td>"
            f'<td class="nowrap">{_esc(span_str)}{cur_pill}</td>'
            f'<td class="nowrap">{age_dy}岁起</td>'
            f'<td class="gz-cell nowrap">{_wx_pill(gz_dy[0], True)}{_wx_pill(gz_dy[1], False)}</td>'
            f'<td class="nowrap">{_esc(ss_dy)}</td>'
            f'<td class="rel-cell">{_render_badges(dy_rel_clean)}</td>'
            f"</tr>"
        )

    def _active_dy_for(year):
        for dy in dy_list:
            if dy.getStartYear() <= year <= dy.getEndYear():
                return dy.getGanZhi()
        return None

    # Table 3: 流年速览表
    ln_rows = []
    for yr in range(y_start, y_end + 1):
        n60 = (yr - 4) % 60
        ln_gz = GAN[n60 % 10] + ZHI[n60 % 12]
        act_dy = _active_dy_for(yr)
        a = analyze(pillars, act_dy, ln_gz, quiet=True, xunkong=day_xunkong)
        is_cur_y = (yr == cur_year)
        tr_cls = ' class="row-current"' if is_cur_y else ""
        now_mark = ' <span class="now-pill">今年</span>' if is_cur_y else ""
        zhou_age = yr - birth_solar_year
        xu_age = zhou_age + 1
        age_str = f"{zhou_age}周 / {xu_age}虚" if zhou_age >= 0 else "—"
        ln_rows.append(
            f"<tr{tr_cls}>"
            f'<td class="nowrap"><strong>{yr}</strong>{now_mark}</td>'
            f'<td class="nowrap muted">{age_str}</td>'
            f'<td class="nowrap">{_esc(act_dy or "—")}</td>'
            f'<td class="gz-cell nowrap">{_wx_pill(ln_gz[0], True)}{_wx_pill(ln_gz[1], False)}</td>'
            f'<td class="nowrap">{_esc(a["shishen"])}</td>'
            f'<td class="rel-cell">{_render_badges(a["relations"])}</td>'
            f"</tr>"
        )

    # 五行柱状条
    wx_bars = []
    for w in ("木", "火", "土", "金", "水"):
        c = wx_cnt[w]
        w_pct = (c / max_wx) * 100.0 if c > 0 else 0.0
        zero_note = ' <span class="wx-miss">缺</span>' if c == 0 else ""
        wx_bars.append(
            f'<div class="wx-row">'
            f'<span class="wx-label" style="color:{WX_COLORS[w]}">{w}</span>'
            f'<div class="wx-track"><div class="wx-fill" style="width:{w_pct:.1f}%;background:{WX_COLORS[w]}"></div></div>'
            f'<span class="wx-val">{c}{zero_note}</span>'
            f"</div>"
        )

    sex_str = "男" if sex == 1 else "女"
    sect_str = "子初换日 (sect=1)" if sect == 1 else "子正换日 (sect=2)"
    loc_str = f"{place}（东经 {lon_used:.2f}°）" if (place and lon_used is not None) else (
        f"东经 {lon_used:.2f}°" if lon_used is not None else (place or "未提供（未做真太阳时校正）")
    )
    solar_in_str = f"{y}-{abs(mo):02d}-{d:02d} {hh:02d}:{mi:02d}" + (
        "（农历闰月）" if (is_lunar and leap) else ("（农历）" if is_lunar else "（公历）")
    )
    notes_html = "".join(f"<li>{_esc(n)}</li>" for n in notes) if notes else "<li>未启用真太阳时校正</li>"
    ws_detail_html = "".join(f"<li>{_esc(line)}</li>" for line in ws_detail)
    gen_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    dst_banner = (
        '<div class="alert-dst"><strong>夏令时告警：</strong>该日期处于中国夏令时期间（1986–1991），若按当时钟表时间记录，请加上 <code>--dst</code> / <code>dst=True</code> 重新排盘。</div>'
        if dst_warning else ""
    )
    th_priority_cls = "th-high" if tiaohou["season"] in ("冬季", "夏季") else "th-low"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>子平八字排盘看板 · {_esc(name)}</title>
<style>
  :root {{
    --bg: #f6f4ef;
    --card: #ffffff;
    --ink: #1f242c;
    --muted: #667080;
    --line: #e5e0d5;
    --accent: #8c4a27;
    --highlight: #fff8e6;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 24px 16px 40px;
    background: var(--bg);
    color: var(--ink);
    font-family: "PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", "Noto Sans SC", system-ui, -apple-system, sans-serif;
    line-height: 1.55;
    font-size: 14px;
  }}
  .wrap {{ max-width: 1080px; margin: 0 auto; }}
  .card {{
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 20px 22px;
    margin-bottom: 18px;
    box-shadow: 0 2px 8px rgba(31, 36, 44, 0.04);
  }}
  .header-top {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px 16px;
    border-bottom: 1px solid var(--line);
    padding-bottom: 12px;
    margin-bottom: 14px;
  }}
  h1 {{ margin: 0; font-size: 22px; font-weight: 700; letter-spacing: 0.5px; }}
  .subtitle {{ color: var(--muted); font-size: 13px; }}
  h2 {{
    margin: 0 0 12px;
    font-size: 16px;
    font-weight: 700;
    color: var(--accent);
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .alert-dst {{
    background: #fef2f2;
    border: 1px solid #fca5a5;
    color: #991b1b;
    padding: 10px 14px;
    border-radius: 8px;
    margin-bottom: 14px;
    font-size: 13px;
  }}
  .meta-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 8px 18px;
    margin-bottom: 14px;
  }}
  .meta-item {{ font-size: 13.5px; }}
  .meta-label {{ color: var(--muted); margin-right: 6px; }}
  .note-list {{
    margin: 6px 0 12px;
    padding: 10px 14px 10px 28px;
    background: #faf8f3;
    border-radius: 8px;
    border: 1px dashed var(--line);
    font-size: 13px;
    color: #4a5260;
  }}
  .tiaohou-box {{
    padding: 10px 12px;
    border-radius: 8px;
    margin-bottom: 12px;
    font-size: 13px;
    border: 1px solid var(--line);
    background: #fcfaf5;
  }}
  .th-high {{ border-left: 4px solid #c94a38; }}
  .th-mid  {{ border-left: 4px solid #d97706; }}
  .th-low  {{ border-left: 4px solid #6b7280; }}
  .ss-wrap {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px 14px;
    font-size: 13px;
    padding: 10px 12px;
    background: #faf9f6;
    border-radius: 8px;
    margin-bottom: 6px;
  }}
  .ss-note {{
    font-size: 12px;
    color: var(--muted);
    margin: 0 0 14px 4px;
  }}
  .metrics-grid {{
    display: grid;
    grid-template-columns: 1.25fr 1fr;
    gap: 18px;
  }}
  @media (max-width: 760px) {{
    .metrics-grid {{ grid-template-columns: 1fr; }}
  }}
  .panel {{
    background: #faf9f6;
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 14px 16px;
  }}
  .panel-title {{
    font-weight: 700;
    font-size: 14px;
    margin-bottom: 10px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .ws-bar-wrap {{
    position: relative;
    height: 12px;
    background: linear-gradient(90deg, #dceaf7 0%, #f1efe9 43%, #f9dfd7 100%);
    border-radius: 999px;
    margin: 10px 0 8px;
    border: 1px solid #dfd9cc;
  }}
  .ws-zero {{
    position: absolute;
    top: -3px;
    bottom: -3px;
    width: 2px;
    background: #9aa3b2;
  }}
  .ws-marker {{
    position: absolute;
    top: -4px;
    width: 18px;
    height: 18px;
    margin-left: -9px;
    border-radius: 50%;
    background: var(--accent);
    border: 2px solid #fff;
    box-shadow: 0 1px 4px rgba(0,0,0,0.25);
  }}
  .ws-scale {{
    display: flex;
    justify-content: space-between;
    font-size: 11.5px;
    color: var(--muted);
    margin-bottom: 8px;
  }}
  .ws-detail {{
    margin: 6px 0 0;
    padding-left: 18px;
    font-size: 12.5px;
    color: #464e5c;
  }}
  .tag-strong, .tag-weak, .tag-mid {{
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
  }}
  .tag-strong {{ background: #fdebe7; color: #b23b2a; }}
  .tag-weak {{ background: #e6f1fa; color: #1f5f94; }}
  .tag-mid {{ background: #f2ece0; color: #7a5828; }}
  .wx-row {{
    display: grid;
    grid-template-columns: 24px 1fr 48px;
    align-items: center;
    gap: 10px;
    margin-bottom: 8px;
    font-size: 13px;
  }}
  .wx-label {{ font-weight: 700; text-align: center; }}
  .wx-track {{
    height: 10px;
    background: #ece8de;
    border-radius: 999px;
    overflow: hidden;
  }}
  .wx-fill {{ height: 100%; border-radius: 999px; }}
  .wx-val {{ font-weight: 600; text-align: right; }}
  .wx-miss {{
    display: inline-block;
    margin-left: 4px;
    padding: 0 5px;
    font-size: 11px;
    border-radius: 4px;
    background: #fde8e8;
    color: #b42318;
  }}
  .table-wrap {{ overflow-x: auto; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13.5px;
  }}
  th, td {{
    padding: 9px 10px;
    border-bottom: 1px solid var(--line);
    text-align: left;
    vertical-align: middle;
  }}
  th {{
    background: #f5f2ea;
    color: #4a4338;
    font-weight: 700;
    white-space: nowrap;
  }}
  tr.row-current {{ background: var(--highlight); }}
  .gz-cell {{ font-size: 17px; font-weight: 700; letter-spacing: 2px; }}
  .day-badge {{
    display: inline-block;
    padding: 1px 7px;
    border-radius: 4px;
    background: var(--accent);
    color: #fff;
    font-size: 12px;
    font-weight: 600;
  }}
  .now-pill {{
    display: inline-block;
    margin-left: 5px;
    padding: 1px 6px;
    border-radius: 4px;
    background: #d97706;
    color: #fff;
    font-size: 11px;
    font-weight: 600;
  }}
  .nowrap {{ white-space: nowrap; }}
  .muted {{ color: var(--muted); }}
  .rel-cell {{ line-height: 1.9; }}
  .badge {{
    display: inline-block;
    padding: 1px 7px;
    margin: 1px 3px 1px 0;
    border-radius: 5px;
    font-size: 12px;
    border: 1px solid transparent;
  }}
  .badge-critical {{ background: #7f1d1d; color: #fff; border-color: #7f1d1d; font-weight: 700; }}
  .badge-clash {{ background: #fef2f2; color: #b91c1c; border-color: #fecaca; font-weight: 600; }}
  .badge-combo {{ background: #f3e8ff; color: #6b21a8; border-color: #e9d5ff; font-weight: 600; }}
  .badge-strong {{ background: #eff6ff; color: #1d4ed8; border-color: #bfdbfe; font-weight: 600; }}
  .badge-fuyin {{ background: #fff7ed; color: #c2410c; border-color: #fed7aa; }}
  .badge-harm  {{ background: #fefce8; color: #854d0e; border-color: #fef08a; }}
  .badge-he    {{ background: #ecfdf5; color: #047857; border-color: #a7f3d0; }}
  .badge-neutral {{ background: #f3f4f6; color: #374151; border-color: #e5e7eb; }}
  .footer {{
    color: var(--muted);
    font-size: 12.5px;
    padding: 8px 4px 0;
    line-height: 1.65;
  }}
  @media print {{
    body {{ background: #fff; padding: 0; }}
    .card {{ box-shadow: none; break-inside: avoid; }}
  }}
</style>
</head>
<body>
<div class="wrap">

  <section class="card">
    <div class="header-top">
      <h1>子平八字排盘看板 · {_esc(name)}（{sex_str}）</h1>
      <span class="subtitle">生成时间 {_esc(gen_time)} · 口径：{_esc(sect_str)}</span>
    </div>

    {dst_banner}

    <div class="meta-grid">
      <div class="meta-item"><span class="meta-label">输入时间</span>{_esc(solar_in_str)}</div>
      <div class="meta-item"><span class="meta-label">对应农历</span>{_esc(lunar.toString())}（生肖{_esc(lunar.getYearShengXiao())}）</div>
      <div class="meta-item"><span class="meta-label">出生地/经度</span>{_esc(loc_str)}</div>
      <div class="meta-item"><span class="meta-label">起运与交运</span>{_esc(qiyun_str)}</div>
      <div class="meta-item"><span class="meta-label">胎元/命宫/身宫</span>{_esc(ec.getTaiYuan())} / {_esc(ec.getMingGong())} / {_esc(ec.getShenGong())}</div>
      <div class="meta-item"><span class="meta-label">日主与坐支</span>{_esc(rigan)}（{_esc(WX_GAN[rigan])}）生于{_esc(sizhu_month(zhis[1]))}月 · 坐支{_esc(changsheng(rigan, zhis[2]))}</div>
    </div>

    <ul class="note-list">{notes_html}</ul>

    <div class="tiaohou-box {th_priority_cls}"><strong>调候提示：</strong>{_esc(tiaohou["note"])}</div>

    <div class="ss-wrap"><span class="meta-label">常用神煞（辅助）：</span>{ss_html}</div>
    <p class="ss-note">注：{_esc(SHENSHA_NOTE)}</p>

    <div class="metrics-grid">
      <div class="panel">
        <div class="panel-title">
          <span>双向旺衰量化（启发式参考，非定论）</span>
          <span class="{verdict_cls}">{total:+.1f} · {verdict}</span>
        </div>
        <div class="ws-bar-wrap">
          <div class="ws-zero" style="left:{zero_pct:.1f}%"></div>
          <div class="ws-marker" style="left:{pct:.1f}%"></div>
        </div>
        <div class="ws-scale"><span>偏弱（−60）</span><span>0</span><span>偏旺（+80）</span></div>
        <ul class="ws-detail">{ws_detail_html}</ul>
      </div>

      <div class="panel">
        <div class="panel-title">
          <span>五行力量（四柱干支本气计数）</span>
          <span class="muted">共 8 字</span>
        </div>
        {"".join(wx_bars)}
      </div>
    </div>
  </section>

  <section class="card">
    <h2>表一 · 四柱排盘</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>柱位</th>
            <th>干支</th>
            <th>天干十神</th>
            <th>地支藏干与十神</th>
            <th>纳音</th>
            <th>星运</th>
            <th>空亡</th>
          </tr>
        </thead>
        <tbody>
          {"".join(pillar_rows)}
        </tbody>
      </table>
    </div>
  </section>

  <section class="card">
    <h2>表二 · 大运总览（8步）</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>步序</th>
            <th>交运区间</th>
            <th>起运虚岁</th>
            <th>大运干支</th>
            <th>天干十神</th>
            <th>与原局关键冲合信号（按 [极强]/[强]/[辅] 分级）</th>
          </tr>
        </thead>
        <tbody>
          {"".join(dy_rows)}
        </tbody>
      </table>
    </div>
  </section>

  <section class="card">
    <h2>表三 · 流年速览（{y_start}–{y_end}）</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>年份</th>
            <th>年龄</th>
            <th>当值大运</th>
            <th>流年干支</th>
            <th>流年十神</th>
            <th>冲刑合害 / 岁运并临 / 空亡填实</th>
          </tr>
        </thead>
        <tbody>
          {"".join(ln_rows)}
        </tbody>
      </table>
    </div>
  </section>

  <footer class="footer">
    <strong>数据口径说明：</strong>本页面全部四柱、大运、十神、调候与分级冲刑合害数据由本地引擎 <code>paipan.py</code> 与 <code>liunian.py</code> 直接计算生成（硬排盘，非人工手推）。旺衰量化分数仅作参考，最终身强身弱、格局、喜忌调候与具体事件推断，须另结合《判断方法论》、事件类型优先原则与可证伪反证条件综合判断。
  </footer>

</div>
</body>
</html>
"""


def _parse_years(spec):
    if not spec:
        return None
    parts = spec.split("-")
    if len(parts) != 2:
        raise ValueError(f"--years 格式应为 START-END，例如 2025-2038，收到: {spec!r}")
    a, b = int(parts[0]), int(parts[1])
    if a > b:
        raise ValueError(f"起始年份 {a} 不能大于结束年份 {b}")
    return (a, b)


def main():
    p = argparse.ArgumentParser(description="子平八字离线单页 HTML 看板生成器")
    p.add_argument("--date", required=True, help="出生日期 YYYY-MM-DD")
    p.add_argument("--time", required=True, help="出生时间 HH:MM")
    p.add_argument("--sex", type=int, required=True, choices=[0, 1], help="性别: 1男 0女")
    p.add_argument("--lon", type=float, default=None, help="出生地东经（显式传入时覆盖 --place 查表）")
    p.add_argument("--name", default="命主", help="展示名称（支持化名）")
    p.add_argument("--place", default="", help="出生地名称（自动查内置经度表并展示）")
    p.add_argument("--years", default="", help="流年区间 START-END（默认今年前1年到后12年）")
    p.add_argument("--tz", type=float, default=8.0, help="标准时区（默认 8.0 东八区）")
    p.add_argument("--dst", action="store_true", help="是否夏令时（减 60 分钟）")
    p.add_argument("--sect", type=int, default=1, choices=[1, 2], help="1=子初换日(默认) 2=子正换日")
    p.add_argument("--lunar", action="store_true", help="输入日期为农历")
    p.add_argument("--leap", action="store_true", help="配合 --lunar 使用，表示闰月")
    p.add_argument("--out", required=True, help="输出 HTML 文件路径")
    args = p.parse_args()

    y, mo, d = (int(x) for x in args.date.split("-"))
    hh, mi = (int(x) for x in args.time.split(":"))
    years = _parse_years(args.years)

    doc = build_html(
        y, mo, d, hh, mi,
        sex=args.sex, lon=args.lon, name=args.name, place=args.place,
        years=years, tz=args.tz, dst=args.dst, sect=args.sect,
        is_lunar=args.lunar, leap=args.leap,
    )
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")
    print(f"已生成 HTML 看板: {out_path} ({len(doc.encode('utf-8'))} 字节)")


if __name__ == "__main__":
    main()
