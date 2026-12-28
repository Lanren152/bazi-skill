# -*- coding: utf-8 -*-
"""
子平八字离线单页 HTML 看板与完整报告生成器  render_html.py
==========================================================
严格复用 paipan.py 与 liunian.py 的计算结果（单一事实源，零重复算法、零外部资源）。
支持两种模式：
  1. 基础硬数据看板（不传 --analysis）：四柱排盘 + 8步大运 + 多年分级流年。
  2. 完整可视化报告（传入 --analysis report.json）：在硬数据三表之外，
     注入定性总览、分项推演卡片（收益/代价/触发条件）、历史验证对账表、
     未来可证伪预测与可勾选防护清单、合盘/家人对照、日常趋避补益。

用法示例:
  python -X utf8 render_html.py --date 1992-05-20 --time 10:30 --place 北京 --sex 1 --name 示例男命 --years 2025-2038 --out demo.html
  python -X utf8 render_html.py --date 1992-05-20 --time 10:30 --place 北京 --sex 1 --name 示例男命 --years 2025-2038 --analysis analysis.json --out report.html
"""
import argparse
import datetime
import html
import json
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


def _acc_badge(acc):
    t = str(acc or "")
    if "准确" in t:
        cls = "acc-exact"
    elif "类型" in t:
        cls = "acc-type"
    elif "部分" in t:
        cls = "acc-part"
    elif "未命中" in t or "假阳性" in t or "偏弱" in t:
        cls = "acc-miss"
    else:
        cls = "acc-na"
    return f'<span class="acc-pill {cls}">{_esc(t or "待核对")}</span>'


def _render_tags(items, cls_name):
    if not items:
        return '<span class="muted">无</span>'
    return "".join(f'<span class="elem-pill {cls_name}">{_esc(x)}</span>' for x in items)


def _render_analysis_sections(analysis):
    """将软判断 JSON 渲染为结构化 HTML 区块，同时返回目录锚点列表。"""
    if not analysis or not isinstance(analysis, dict):
        return "", []

    sections = []
    nav_items = []

    # 1. 命局定性总览
    summary = analysis.get("summary")
    if isinstance(summary, dict) and summary:
        nav_items.append(("sec-summary", "定性总览"))
        headline = summary.get("headline", "")
        strength = summary.get("strength", "")
        pattern = summary.get("pattern", "")
        favorable = summary.get("favorable", [])
        unfavorable = summary.get("unfavorable", [])
        neutral = summary.get("neutral", [])
        points = summary.get("points", [])

        pts_html = "".join(f"<li>{_esc(p)}</li>" for p in points) if points else ""
        sections.append(f"""
  <section class="card soft-card" id="sec-summary" aria-labelledby="h-summary">
    <div class="section-head">
      <h2 id="h-summary">定性总览 · 命局底色与喜忌</h2>
      <span class="soft-tag">软判断 · 综合定性</span>
    </div>
    {f'<p class="lead-quote">{_esc(headline)}</p>' if headline else ''}
    <div class="summary-grid">
      <div class="summary-box">
        <div class="sum-k">定性身强弱</div>
        <div class="sum-v">{_esc(strength or "待定")}</div>
      </div>
      <div class="summary-box">
        <div class="sum-k">格局口径</div>
        <div class="sum-v">{_esc(pattern or "待定")}</div>
      </div>
      <div class="summary-box">
        <div class="sum-k">喜用神</div>
        <div class="sum-v">{_render_tags(favorable, "elem-good")}</div>
      </div>
      <div class="summary-box">
        <div class="sum-k">忌神</div>
        <div class="sum-v">{_render_tags(unfavorable, "elem-bad")}</div>
      </div>
      {f'<div class="summary-box"><div class="sum-k">中性/看配合</div><div class="sum-v">{_render_tags(neutral, "elem-mid")}</div></div>' if neutral else ''}
    </div>
    {f'<ul class="plain-list">{pts_html}</ul>' if pts_html else ''}
  </section>""")

    # 2. 分项推演卡片（性格、事业财运、婚姻、健康、六亲、子女晚年等）
    dims = analysis.get("dimensions")
    if isinstance(dims, list) and dims:
        nav_items.append(("sec-dimensions", "分项推演"))
        cards = []
        for item in dims:
            if not isinstance(item, dict):
                continue
            title = item.get("title", "分项")
            basis = item.get("basis", "")
            plain = item.get("plain", "")
            gain = item.get("gain", "")
            risk = item.get("risk", "")
            trigger = item.get("trigger", "")
            cards.append(f"""
      <article class="dim-card">
        <h3>{_esc(title)}</h3>
        {f'<p class="dim-basis"><span class="meta-label">命理依据</span>{_esc(basis)}</p>' if basis else ''}
        {f'<p class="dim-plain">{_esc(plain)}</p>' if plain else ''}
        <div class="tri-grid">
          {f'<div class="tri-box tri-gain"><div class="tri-k">收益</div><div class="tri-v">{_esc(gain)}</div></div>' if gain else ''}
          {f'<div class="tri-box tri-risk"><div class="tri-k">代价 / 风险</div><div class="tri-v">{_esc(risk)}</div></div>' if risk else ''}
          {f'<div class="tri-box tri-trig"><div class="tri-k">触发条件</div><div class="tri-v">{_esc(trigger)}</div></div>' if trigger else ''}
        </div>
      </article>""")
        sections.append(f"""
  <section class="card soft-card" id="sec-dimensions" aria-labelledby="h-dimensions">
    <div class="section-head">
      <h2 id="h-dimensions">分项推演 · 性格、事业、感情、健康与六亲</h2>
      <span class="soft-tag">常态倾向 · 机制拆解</span>
    </div>
    <div class="dim-grid">{"".join(cards)}</div>
  </section>""")

    # 3. 历史事件校验对账表
    vals = analysis.get("validations")
    if isinstance(vals, list) and vals:
        nav_items.append(("sec-validations", "历史校验"))
        v_rows = []
        for v in vals:
            if not isinstance(v, dict):
                continue
            v_rows.append(
                f"<tr>"
                f'<td class="nowrap"><strong>{_esc(v.get("year", ""))}</strong></td>'
                f'<td class="nowrap">{_esc(v.get("pillar", ""))}</td>'
                f'<td>{_esc(v.get("signal", ""))}</td>'
                f'<td class="nowrap">{_esc(v.get("event_type", ""))}</td>'
                f'<td>{_esc(v.get("actual", ""))}</td>'
                f'<td class="nowrap">{_acc_badge(v.get("accuracy", ""))}</td>'
                f'<td>{_esc(v.get("note", ""))}</td>'
                f"</tr>"
            )
        sections.append(f"""
  <section class="card soft-card" id="sec-validations" aria-labelledby="h-validations">
    <div class="section-head">
      <h2 id="h-validations">历史事件校验对账（事后解读）</h2>
      <span class="soft-tag">对上说对上 · 弱信号直认</span>
    </div>
    <p class="sec-desc">已发生事件拿来核对盘面属于事后解读，主要用来识别命盘对哪类信号最敏感，不能等同于提前全中。</p>
    <div class="table-wrap">
      <table>
        <caption class="sr-only">历史事件校验对账表</caption>
        <thead>
          <tr>
            <th scope="col">年份</th>
            <th scope="col">大运 / 流年</th>
            <th scope="col">引擎信号</th>
            <th scope="col">事件类型</th>
            <th scope="col">实际发生</th>
            <th scope="col">核对分级</th>
            <th scope="col">说明</th>
          </tr>
        </thead>
        <tbody>{"".join(v_rows)}</tbody>
      </table>
    </div>
  </section>""")

    # 4. 未来可证伪预测与可勾选防护清单
    forecasts = analysis.get("forecasts")
    if isinstance(forecasts, list) and forecasts:
        nav_items.append(("sec-forecasts", "未来预测与防护"))
        f_cards = []
        for idx, fc in enumerate(forecasts, 1):
            if not isinstance(fc, dict):
                continue
            yr = fc.get("year", "")
            title = fc.get("title", "")
            level = fc.get("level", "")
            main_type = fc.get("main_type", "")
            nature = fc.get("nature", "")
            candidates = fc.get("candidates", "")
            confidence = fc.get("confidence", "")
            falsification = fc.get("falsification", "")
            checklist = fc.get("checklist", [])

            lvl_cls = "lvl-warn" if any(k in str(level) for k in ("防守", "高危", "大考", "预警")) else (
                "lvl-good" if any(k in str(level) for k in ("利好", "推进", "顺")) else "lvl-mid"
            )
            chk_html = ""
            if checklist:
                chk_items = []
                for j, c_txt in enumerate(checklist, 1):
                    cid = f"chk-{idx}-{j}"
                    chk_items.append(
                        f'<li class="chk-item">'
                        f'<input type="checkbox" id="{cid}">'
                        f'<label for="{cid}">{_esc(c_txt)}</label>'
                        f"</li>"
                    )
                chk_html = f'<div class="chk-box"><div class="chk-title">可执行防护 / 行动清单</div><ul class="chk-list">{"".join(chk_items)}</ul></div>'

            f_cards.append(f"""
      <article class="fc-card">
        <div class="fc-head">
          <h3>{_esc(yr)} · {_esc(title)}</h3>
          {f'<span class="lvl-pill {lvl_cls}">{_esc(level)}</span>' if level else ''}
        </div>
        <dl class="fc-dl">
          {f'<dt>主类型</dt><dd>{_esc(main_type)}</dd>' if main_type else ''}
          {f'<dt>变化性质</dt><dd>{_esc(nature)}</dd>' if nature else ''}
          {f'<dt>候选排序</dt><dd>{_esc(candidates)}</dd>' if candidates else ''}
          {f'<dt>把握度</dt><dd>{_esc(confidence)}</dd>' if confidence else ''}
          {f'<dt>反证条件</dt><dd class="falsify">{_esc(falsification)}</dd>' if falsification else ''}
        </dl>
        {chk_html}
      </article>""")
        sections.append(f"""
  <section class="card soft-card" id="sec-forecasts" aria-labelledby="h-forecasts">
    <div class="section-head">
      <h2 id="h-forecasts">未来可证伪预测与防护清单</h2>
      <span class="soft-tag">提前留证 · 到期复盘</span>
    </div>
    <div class="fc-grid">{"".join(f_cards)}</div>
  </section>""")

    # 5. 合盘与家人对照
    rels = analysis.get("relations")
    if isinstance(rels, list) and rels:
        nav_items.append(("sec-relations", "合盘与家人"))
        r_cards = []
        for rl in rels:
            if not isinstance(rl, dict):
                continue
            person = rl.get("person", "")
            pillars_str = rl.get("pillars", "")
            syn = rl.get("synergy", [])
            fric = rl.get("friction", [])
            adv = rl.get("advice", "")
            syn_li = "".join(f"<li>{_esc(x)}</li>" for x in syn)
            fric_li = "".join(f"<li>{_esc(x)}</li>" for x in fric)
            r_cards.append(f"""
      <article class="rel-card">
        <div class="rel-head">
          <h3>{_esc(person)}</h3>
          {f'<span class="rel-pillars">{_esc(pillars_str)}</span>' if pillars_str else ''}
        </div>
        <div class="rel-cols">
          {f'<div class="rel-col rel-good"><h4>契合与互补</h4><ul>{syn_li}</ul></div>' if syn_li else ''}
          {f'<div class="rel-col rel-warn"><h4>磨合与注意点</h4><ul>{fric_li}</ul></div>' if fric_li else ''}
        </div>
        {f'<p class="rel-adv"><strong>相处与分工建议：</strong>{_esc(adv)}</p>' if adv else ''}
      </article>""")
        sections.append(f"""
  <section class="card soft-card" id="sec-relations" aria-labelledby="h-relations">
    <div class="section-head">
      <h2 id="h-relations">合盘与家人对照</h2>
      <span class="soft-tag">多盘协同 · 趋利避害</span>
    </div>
    <div class="rel-grid">{"".join(r_cards)}</div>
  </section>""")

    # 6. 趋避与日常补益
    rems = analysis.get("remedies")
    if isinstance(rems, list) and rems:
        nav_items.append(("sec-remedies", "日常补益与趋避"))
        rem_cards = []
        for rm in rems:
            if not isinstance(rm, dict):
                continue
            cat = rm.get("category", "")
            items = rm.get("items", [])
            li = "".join(f"<li>{_esc(x)}</li>" for x in items)
            rem_cards.append(
                f'<div class="rem-box"><h3>{_esc(cat)}</h3><ul>{li}</ul></div>'
            )
        sections.append(f"""
  <section class="card soft-card" id="sec-remedies" aria-labelledby="h-remedies">
    <div class="section-head">
      <h2 id="h-remedies">日常补益与趋避落地</h2>
      <span class="soft-tag">依用神落地</span>
    </div>
    <div class="rem-grid">{"".join(rem_cards)}</div>
  </section>""")

    return "".join(sections), nav_items


def build_html(
    y, mo, d, hh, mi,
    sex=1, lon=None, name="未命名", place="",
    years=None, tz=8.0, dst=False, sect=1,
    is_lunar=False, leap=False,
    analysis=None,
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
            f'<th scope="row">{col_names[i]}</th>'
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
            f'<th scope="row" class="nowrap">{yr}{now_mark}</th>'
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
            f'<div class="wx-track" aria-hidden="true"><div class="wx-fill" style="width:{w_pct:.1f}%;background:{WX_COLORS[w]}"></div></div>'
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
        '<div class="alert-dst" role="alert"><strong>夏令时告警：</strong>该日期处于中国夏令时期间（1986–1991），若按当时钟表时间记录，请加上 <code>--dst</code> / <code>dst=True</code> 重新排盘。</div>'
        if dst_warning else ""
    )
    th_priority_cls = "th-high" if tiaohou["season"] in ("冬季", "夏季") else "th-low"

    # 软判断扩展模块
    soft_html, soft_nav = _render_analysis_sections(analysis)
    is_full_report = bool(soft_html)
    page_title_prefix = "子平八字完整报告" if is_full_report else "子平八字排盘看板"

    nav_links = [
        ("sec-meta", "基础信息"),
        ("sec-pillars", "四柱排盘"),
        ("sec-dayun", "8步大运"),
        ("sec-liunian", "流年速览"),
    ] + soft_nav
    nav_html = "".join(f'<a href="#{aid}">{_esc(lbl)}</a>' for aid, lbl in nav_links)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title_prefix} · {_esc(name)}</title>
<style>
  :root {{
    --bg: #f6f4ef;
    --card: #ffffff;
    --ink: #1f242c;
    --muted: #5a6475;
    --line: #e5e0d5;
    --accent: #8c4a27;
    --highlight: #fff8e6;
    --soft-bg: #faf9f6;
  }}
  body.hc-mode {{
    --bg: #0f1115;
    --card: #181c23;
    --ink: #f8fafc;
    --muted: #cbd5e1;
    --line: #334155;
    --accent: #fbbf24;
    --highlight: #2d2612;
    --soft-bg: #11151c;
    font-size: 18px;
    line-height: 1.75;
  }}
  body.hc-mode th {{ background: #222936; color: #fde68a; }}
  body.hc-mode .note-list,
  body.hc-mode .tiaohou-box,
  body.hc-mode .ss-wrap,
  body.hc-mode .panel,
  body.hc-mode .summary-box,
  body.hc-mode .dim-card,
  body.hc-mode .fc-card,
  body.hc-mode .rel-card,
  body.hc-mode .rem-box {{
    background: #141820;
    color: #f8fafc;
    border-color: #475569;
  }}
  body.hc-mode .ws-detail,
  body.hc-mode .note-list,
  body.hc-mode .sec-desc {{ color: #e2e8f0; }}
  body.hc-mode .gz-char {{ color: #fde68a !important; }}
  body.hc-mode .tri-gain {{ background: #0f291e; border-color: #166534; }}
  body.hc-mode .tri-risk {{ background: #2c1414; border-color: #991b1b; }}
  body.hc-mode .tri-trig {{ background: #172033; border-color: #1d4ed8; }}
  body.hc-mode .chk-box {{ background: #1e2430; border-color: #475569; }}
  body.hc-mode a {{ color: #93c5fd; }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 18px 16px 48px;
    background: var(--bg);
    color: var(--ink);
    font-family: "PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", "Noto Sans SC", system-ui, -apple-system, sans-serif;
    line-height: 1.6;
    font-size: 14.5px;
  }}
  .sr-only {{
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    border: 0;
  }}
  .skip-link {{
    position: absolute;
    left: -9999px;
    top: 8px;
    background: var(--accent);
    color: #fff;
    padding: 8px 14px;
    border-radius: 6px;
    z-index: 999;
    text-decoration: none;
  }}
  .skip-link:focus {{ left: 16px; }}
  .wrap {{ max-width: 1080px; margin: 0 auto; }}
  .toolbar {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
    padding: 10px 14px;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 10px;
  }}
  .toc-nav {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px 12px;
    font-size: 13px;
  }}
  .toc-nav a {{
    color: var(--accent);
    text-decoration: none;
    font-weight: 600;
    padding: 2px 6px;
    border-radius: 4px;
  }}
  .toc-nav a:hover, .toc-nav a:focus {{
    text-decoration: underline;
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }}
  .tool-btns {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }}
  .tool-btn {{
    appearance: none;
    border: 1px solid var(--line);
    background: var(--soft-bg);
    color: var(--ink);
    padding: 5px 11px;
    border-radius: 6px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
  }}
  .tool-btn:hover, .tool-btn:focus {{
    border-color: var(--accent);
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }}
  .tool-btn[aria-pressed="true"] {{
    background: var(--accent);
    color: #111;
    border-color: var(--accent);
  }}
  .copy-status {{
    font-size: 12px;
    color: var(--accent);
    font-weight: 600;
  }}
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
  .section-head {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 12px;
  }}
  h2 {{
    margin: 0 0 12px;
    font-size: 16.5px;
    font-weight: 700;
    color: var(--accent);
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .section-head h2 {{ margin-bottom: 0; }}
  h3 {{ margin: 0 0 8px; font-size: 15px; color: var(--ink); }}
  h4 {{ margin: 0 0 6px; font-size: 13.5px; color: var(--accent); }}
  .soft-tag {{
    font-size: 12px;
    padding: 2px 9px;
    border-radius: 999px;
    background: #f5efe6;
    color: #7c421f;
    font-weight: 600;
  }}
  body.hc-mode .soft-tag {{ background: #2d2612; color: #fde68a; }}
  .sec-desc {{
    margin: 0 0 12px;
    font-size: 13px;
    color: var(--muted);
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
  .meta-label {{ color: var(--muted); margin-right: 6px; font-weight: 600; }}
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
    font-size: 13.5px;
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
    background: var(--soft-bg);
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
    background: var(--soft-bg);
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

  /* 软判断扩展样式 */
  .lead-quote {{
    margin: 0 0 14px;
    padding: 12px 14px;
    border-left: 4px solid var(--accent);
    background: var(--soft-bg);
    border-radius: 6px;
    font-size: 14.5px;
    font-weight: 600;
  }}
  .summary-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 10px;
    margin-bottom: 12px;
  }}
  .summary-box {{
    background: var(--soft-bg);
    border: 1px solid var(--line);
    border-radius: 8px;
    padding: 10px 12px;
  }}
  .sum-k {{ font-size: 12px; color: var(--muted); margin-bottom: 4px; }}
  .sum-v {{ font-size: 14px; font-weight: 700; }}
  .elem-pill {{
    display: inline-block;
    padding: 2px 8px;
    margin: 2px 4px 2px 0;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
  }}
  .elem-good {{ background: #ecfdf5; color: #065f46; border: 1px solid #a7f3d0; }}
  .elem-bad  {{ background: #fef2f2; color: #991b1b; border: 1px solid #fecaca; }}
  .elem-mid  {{ background: #f3f4f6; color: #374151; border: 1px solid #d1d5db; }}
  .plain-list {{ margin: 8px 0 0; padding-left: 20px; }}
  .plain-list li {{ margin-bottom: 6px; }}

  .dim-grid {{
    display: grid;
    grid-template-columns: 1fr;
    gap: 14px;
  }}
  .dim-card {{
    background: var(--soft-bg);
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 14px 16px;
  }}
  .dim-basis {{ margin: 0 0 6px; font-size: 12.5px; color: var(--muted); }}
  .dim-plain {{ margin: 0 0 10px; font-size: 14px; }}
  .tri-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px;
  }}
  .tri-box {{
    padding: 9px 11px;
    border-radius: 8px;
    border: 1px solid var(--line);
    font-size: 13px;
  }}
  .tri-gain {{ background: #f0fdf4; border-color: #bbf7d0; }}
  .tri-risk {{ background: #fef2f2; border-color: #fecaca; }}
  .tri-trig {{ background: #eff6ff; border-color: #bfdbfe; }}
  .tri-k {{ font-size: 12px; font-weight: 700; margin-bottom: 4px; opacity: 0.85; }}

  .acc-pill {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
  }}
  .acc-exact {{ background: #dcfce7; color: #166534; }}
  .acc-type  {{ background: #dbeafe; color: #1e40af; }}
  .acc-part  {{ background: #fef3c7; color: #92400e; }}
  .acc-miss  {{ background: #fee2e2; color: #991b1b; }}
  .acc-na    {{ background: #f3f4f6; color: #4b5563; }}

  .fc-grid {{
    display: grid;
    grid-template-columns: 1fr;
    gap: 14px;
  }}
  .fc-card {{
    background: var(--soft-bg);
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 14px 16px;
  }}
  .fc-head {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .lvl-pill {{
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
  }}
  .lvl-warn {{ background: #fee2e2; color: #991b1b; }}
  .lvl-good {{ background: #dcfce7; color: #166534; }}
  .lvl-mid  {{ background: #fef3c7; color: #92400e; }}
  .fc-dl {{
    display: grid;
    grid-template-columns: 92px 1fr;
    gap: 6px 12px;
    margin: 0 0 10px;
    font-size: 13.5px;
  }}
  .fc-dl dt {{ color: var(--muted); font-weight: 600; }}
  .fc-dl dd {{ margin: 0; }}
  .falsify {{ color: var(--accent); font-weight: 600; }}
  .chk-box {{
    margin-top: 10px;
    padding: 10px 12px;
    background: #fff;
    border: 1px solid var(--line);
    border-radius: 8px;
  }}
  .chk-title {{ font-size: 13px; font-weight: 700; margin-bottom: 6px; color: var(--accent); }}
  .chk-list {{ list-style: none; margin: 0; padding: 0; }}
  .chk-item {{
    display: flex;
    align-items: flex-start;
    gap: 8px;
    margin-bottom: 6px;
    font-size: 13.5px;
  }}
  .chk-item input {{ margin-top: 4px; width: 16px; height: 16px; cursor: pointer; }}
  .chk-item label {{ cursor: pointer; }}

  .rel-grid {{ display: grid; grid-template-columns: 1fr; gap: 14px; }}
  .rel-card {{
    background: var(--soft-bg);
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 14px 16px;
  }}
  .rel-head {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .rel-pillars {{
    font-size: 13px;
    font-weight: 700;
    padding: 2px 9px;
    background: #f2ece0;
    color: #5c3a1e;
    border-radius: 6px;
  }}
  .rel-cols {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 12px;
    margin-bottom: 10px;
  }}
  .rel-col ul {{ margin: 0; padding-left: 18px; font-size: 13.5px; }}
  .rel-col li {{ margin-bottom: 4px; }}
  .rel-adv {{ margin: 0; font-size: 13.5px; padding-top: 8px; border-top: 1px dashed var(--line); }}

  .rem-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 12px;
  }}
  .rem-box {{
    background: var(--soft-bg);
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 12px 14px;
  }}
  .rem-box ul {{ margin: 0; padding-left: 18px; font-size: 13.5px; }}
  .rem-box li {{ margin-bottom: 5px; }}

  .footer {{
    color: var(--muted);
    font-size: 12.5px;
    padding: 8px 4px 0;
    line-height: 1.65;
  }}
  @media print {{
    body {{ background: #fff; padding: 0; }}
    .toolbar, .skip-link {{ display: none; }}
    .card {{ box-shadow: none; break-inside: avoid; }}
  }}
</style>
</head>
<body>
<a class="skip-link" href="#main-content">跳到报告正文</a>
<div class="wrap">

  <div class="toolbar" role="region" aria-label="页面导航与显示工具">
    <nav class="toc-nav" aria-label="报告目录">{nav_html}</nav>
    <div class="tool-btns">
      <button type="button" class="tool-btn" id="btn-hc" aria-pressed="false">大字高对比度</button>
      <button type="button" class="tool-btn" id="btn-copy">一键复制纯文本</button>
      <button type="button" class="tool-btn" id="btn-print">打印 / 存PDF</button>
      <span class="copy-status" id="copy-status" aria-live="polite"></span>
    </div>
  </div>

  <main id="main-content">
  <section class="card" id="sec-meta" aria-labelledby="h-main">
    <div class="header-top">
      <h1 id="h-main">{page_title_prefix} · {_esc(name)}（{sex_str}）</h1>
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
        <div class="ws-bar-wrap" aria-hidden="true">
          <div class="ws-zero" style="left:{zero_pct:.1f}%"></div>
          <div class="ws-marker" style="left:{pct:.1f}%"></div>
        </div>
        <div class="ws-scale" aria-hidden="true"><span>偏弱（−60）</span><span>0</span><span>偏旺（+80）</span></div>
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

  <section class="card" id="sec-pillars" aria-labelledby="h-pillars">
    <h2 id="h-pillars">表一 · 四柱排盘</h2>
    <div class="table-wrap">
      <table>
        <caption class="sr-only">四柱排盘硬数据表</caption>
        <thead>
          <tr>
            <th scope="col">柱位</th>
            <th scope="col">干支</th>
            <th scope="col">天干十神</th>
            <th scope="col">地支藏干与十神</th>
            <th scope="col">纳音</th>
            <th scope="col">星运</th>
            <th scope="col">空亡</th>
          </tr>
        </thead>
        <tbody>
          {"".join(pillar_rows)}
        </tbody>
      </table>
    </div>
  </section>

  <section class="card" id="sec-dayun" aria-labelledby="h-dayun">
    <h2 id="h-dayun">表二 · 大运总览（8步）</h2>
    <div class="table-wrap">
      <table>
        <caption class="sr-only">八步大运总览表</caption>
        <thead>
          <tr>
            <th scope="col">步序</th>
            <th scope="col">交运区间</th>
            <th scope="col">起运虚岁</th>
            <th scope="col">大运干支</th>
            <th scope="col">天干十神</th>
            <th scope="col">与原局关键冲合信号（按 [极强]/[强]/[辅] 分级）</th>
          </tr>
        </thead>
        <tbody>
          {"".join(dy_rows)}
        </tbody>
      </table>
    </div>
  </section>

  <section class="card" id="sec-liunian" aria-labelledby="h-liunian">
    <h2 id="h-liunian">表三 · 流年速览（{y_start}–{y_end}）</h2>
    <div class="table-wrap">
      <table>
        <caption class="sr-only">流年作用关系速览表</caption>
        <thead>
          <tr>
            <th scope="col">年份</th>
            <th scope="col">年龄</th>
            <th scope="col">当值大运</th>
            <th scope="col">流年干支</th>
            <th scope="col">流年十神</th>
            <th scope="col">冲刑合害 / 岁运并临 / 空亡填实</th>
          </tr>
        </thead>
        <tbody>
          {"".join(ln_rows)}
        </tbody>
      </table>
    </div>
  </section>

  {soft_html}

  </main>

  <footer class="footer">
    <strong>数据口径说明：</strong>本页面全部四柱、大运、十神、调候与分级冲刑合害数据由本地引擎 <code>paipan.py</code> 与 <code>liunian.py</code> 直接计算生成（硬排盘，非人工手推）。旺衰量化分数仅作参考，定性总览、分项推断、历史核对与未来预测为综合判断，其中历史核对属事后解读，未来预测附带可证伪反证条件。
  </footer>

</div>
<script>
(function() {{
  var hcBtn = document.getElementById("btn-hc");
  if (hcBtn) {{
    hcBtn.addEventListener("click", function() {{
      var on = document.body.classList.toggle("hc-mode");
      hcBtn.setAttribute("aria-pressed", on ? "true" : "false");
    }});
  }}
  var printBtn = document.getElementById("btn-print");
  if (printBtn) {{
    printBtn.addEventListener("click", function() {{ window.print(); }});
  }}
  var copyBtn = document.getElementById("btn-copy");
  var statusEl = document.getElementById("copy-status");
  if (copyBtn) {{
    copyBtn.addEventListener("click", function() {{
      var mainEl = document.getElementById("main-content");
      var text = mainEl ? mainEl.innerText.replace(/\\n{{3,}}/g, "\\n\\n").trim() : "";
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).then(function() {{
          if (statusEl) statusEl.textContent = "已复制纯文本";
          setTimeout(function() {{ if (statusEl) statusEl.textContent = ""; }}, 2500);
        }}, function() {{
          if (statusEl) statusEl.textContent = "复制失败，请手动全选复制";
        }});
      }} else {{
        var ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try {{
          document.execCommand("copy");
          if (statusEl) statusEl.textContent = "已复制纯文本";
        }} catch (e) {{
          if (statusEl) statusEl.textContent = "复制失败，请手动全选复制";
        }}
        document.body.removeChild(ta);
        setTimeout(function() {{ if (statusEl) statusEl.textContent = ""; }}, 2500);
      }}
    }});
  }}
}})();
</script>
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
    p = argparse.ArgumentParser(description="子平八字离线单页 HTML 看板与完整报告生成器")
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
    p.add_argument("--analysis", default="", help="可选：软判断 JSON 文件路径，用于生成完整可视化报告")
    p.add_argument("--out", required=True, help="输出 HTML 文件路径")
    args = p.parse_args()

    y, mo, d = (int(x) for x in args.date.split("-"))
    hh, mi = (int(x) for x in args.time.split(":"))
    years = _parse_years(args.years)

    analysis_data = None
    if args.analysis:
        analysis_path = Path(args.analysis)
        analysis_data = json.loads(analysis_path.read_text(encoding="utf-8"))

    doc = build_html(
        y, mo, d, hh, mi,
        sex=args.sex, lon=args.lon, name=args.name, place=args.place,
        years=years, tz=args.tz, dst=args.dst, sect=args.sect,
        is_lunar=args.lunar, leap=args.leap,
        analysis=analysis_data,
    )
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")
    mode = "完整报告" if analysis_data else "硬数据看板"
    print(f"已生成 HTML {mode}: {out_path} ({len(doc.encode('utf-8'))} 字节)")


if __name__ == "__main__":
    main()
