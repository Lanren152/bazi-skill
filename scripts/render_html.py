# -*- coding: utf-8 -*-
"""
子平八字离线单页 HTML 看板与完整可视化报告生成器  render_html.py
================================================================
严格复用 paipan.py 与 liunian.py 的计算结果（单一事实源，零重复算法、零外部资源）。
视觉与交互架构：
  - 现代东方杂志风：温润宣纸底色 + 墨黛主色 + 朱砂点缀，高留白、强层次。
  - 4 标签页架构（完整报告模式）：
      Tab 1 一眼看懂：大白话总论 + 寒暖喜忌能量卡 + 8步大运竖向阶梯图
      Tab 2 未来节奏：红绿灯年份卡片 + 可勾选行动/防坑清单（本地记忆勾选）
      Tab 3 生活与合盘：手风琴场景卡片（性格/赚钱/感情/父母/朋友/健康）+ 家人合盘 + 日常补益
      Tab 4 对账与原盘：历史校验卡片 + 4列卡牌式四柱排盘（手机零截断）+ 8步大运 + 流年速览
  - 屏幕阅读器友好：标准 WAI-ARIA tablist/tabpanel、语义化标题与表格、一键复制纯文本。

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
    "木": "#26735a",
    "火": "#b83b2a",
    "土": "#a87432",
    "金": "#64748b",
    "水": "#255d8a",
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
        return '<span class="muted">平稳无大冲合</span>'
    return " ".join(f'<span class="badge {_badge_class(r)}">{_esc(r)}</span>' for r in relations)


def _wx_char(ch, is_gan=True):
    wx = WX_GAN[ch] if is_gan else WX_ZHI[ch]
    return f'<span class="gz-char" style="color:{WX_COLORS[wx]}">{_esc(ch)}</span>'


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


def _auto_dayun_scores(dy_list, rigan, total, tiaohou):
    wx_r = WX_GAN[rigan]
    gen_map = {"木": "水", "火": "木", "土": "火", "金": "土", "水": "金"}
    ctrl_map = {"木": "金", "火": "水", "土": "木", "金": "火", "水": "土"}
    need_wx = set()
    if tiaohou["season"] == "冬季":
        need_wx.add("火")
    elif tiaohou["season"] == "夏季":
        need_wx.add("水")
    if total <= 0:
        need_wx.add(wx_r)
        need_wx.add(gen_map[wx_r])
    else:
        need_wx.add(ctrl_map[wx_r])

    out = []
    for dy in dy_list:
        gz = dy.getGanZhi()
        w1, w2 = WX_GAN[gz[0]], WX_ZHI[gz[1]]
        sc = 54 + (16 if w1 in need_wx else -8) + (22 if w2 in need_wx else -10)
        sc = max(24, min(94, sc))
        tag = "顺风上坡" if sc >= 75 else ("平稳蓄力" if sc >= 52 else "磨合承压")
        out.append({"gz": gz, "score": sc, "tag": tag})
    return out


def _render_dayun_ladder(dy_list, cur_year, curve_cfg, rigan, total, tiaohou):
    """竖向人生阶梯能量图：手机与电脑都清晰锐利，零蚂蚁字，读屏按列表顺畅播报。"""
    auto_data = _auto_dayun_scores(dy_list, rigan, total, tiaohou)
    cfg_map = {}
    if isinstance(curve_cfg, list):
        for item in curve_cfg:
            if isinstance(item, dict) and item.get("gz"):
                cfg_map[item["gz"]] = item

    rows = []
    for idx, dy in enumerate(dy_list):
        gz = dy.getGanZhi()
        sy, ey, age = dy.getStartYear(), dy.getEndYear(), dy.getStartAge()
        base = auto_data[idx]
        custom = cfg_map.get(gz, {})
        sc = max(18, min(98, int(custom.get("score", base["score"]))))
        tag = str(custom.get("tag", base["tag"]))
        is_cur = (sy <= cur_year <= ey)

        bar_cls = "bar-high" if sc >= 72 else ("bar-mid" if sc >= 50 else "bar-low")
        row_cls = "ladder-row is-current" if is_cur else "ladder-row"
        cur_badge = '<span class="cur-chip">当前在这里</span>' if is_cur else ""

        rows.append(
            f'<li class="{row_cls}">'
            f'<div class="lad-left">'
            f'<span class="lad-age">{age}岁起</span>'
            f'<span class="lad-yr">{sy}–{ey} · {_esc(gz)}</span>'
            f'</div>'
            f'<div class="lad-mid">'
            f'<div class="lad-bar-bg" aria-hidden="true"><div class="lad-bar-fill {bar_cls}" style="width:{sc}%"></div></div>'
            f'</div>'
            f'<div class="lad-right">'
            f'<span class="lad-tag">{_esc(tag)}</span>{cur_badge}'
            f'</div>'
            f'</li>'
        )
    return f'<ol class="ladder-list" aria-label="人生八步大运走势阶梯">{"".join(rows)}</ol>'


def _render_climate_card(tiaohou, summary):
    """用直观的「寒暖与能量配比」替代容易误导的五行计数条。"""
    season = tiaohou.get("season", "")
    climate = tiaohou.get("climate", "")
    if season == "冬季":
        pos_pct, temp_lbl, temp_desc = 18, "偏寒湿", "生于冬季，底层寒气偏重，核心是「升温暖局 + 稳住底盘」"
    elif season == "夏季":
        pos_pct, temp_lbl, temp_desc = 82, "偏炎燥", "生于夏季，底层火土偏燥，核心是「降温润局 + 留住清气」"
    elif season == "秋季":
        pos_pct, temp_lbl, temp_desc = 36, "偏秋凉", "生于秋季，气候微凉肃杀，重在寒暖微调与力量平衡"
    else:
        pos_pct, temp_lbl, temp_desc = 52, "温和", "气候相对平和，重在扶抑与格局流通"

    fav = summary.get("favorable", []) if isinstance(summary, dict) else []
    unfav = summary.get("unfavorable", []) if isinstance(summary, dict) else []
    fav_li = "".join(f"<li>{_esc(x)}</li>" for x in fav)
    unfav_li = "".join(f"<li>{_esc(x)}</li>" for x in unfav)

    return f"""
    <div class="climate-box">
      <div class="climate-top">
        <span class="climate-title">先天寒暖底色 · {_esc(temp_lbl)}</span>
        <span class="climate-sub">{_esc(climate)}</span>
      </div>
      <div class="thermo-track" aria-hidden="true">
        <div class="thermo-dot" style="left:{pos_pct}%"></div>
      </div>
      <div class="thermo-scale" aria-hidden="true"><span>寒湿</span><span>平和</span><span>炎燥</span></div>
      <p class="climate-desc">{_esc(temp_desc)}</p>
      <div class="energy-duo">
        <div class="energy-card energy-good">
          <div class="energy-k">多靠近 · 最补你的能量</div>
          <ul>{fav_li or "<li>见下方专业调候提示</li>"}</ul>
        </div>
        <div class="energy-card energy-bad">
          <div class="energy-k">要防着 · 最消耗你的能量</div>
          <ul>{unfav_li or "<li>见下方专业旺衰分析</li>"}</ul>
        </div>
      </div>
    </div>"""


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
        f'<span class="ss-chip"><strong>{_esc(k)}</strong>：{_esc("、".join(v))}</span>'
        for k, v in ss_map.items()
    ) or '<span class="muted">无常用神煞</span>'

    verdict = "偏旺" if total > 15 else ("偏弱" if total < -15 else "中和")
    verdict_cls = "tag-strong" if total > 15 else ("tag-weak" if total < -15 else "tag-mid")

    # 大运
    yun = ec.getYun(sex)
    start_solar = yun.getStartSolar()
    qiyun_str = f"{yun.getStartYear()}年{yun.getStartMonth()}月{yun.getStartDay()}天（首次交运 {start_solar.toYmd()}）"
    qiyun_month = start_solar.getMonth()
    dy_list = yun.getDaYun()[1:9]
    cur_year = datetime.date.today().year
    y_start, y_end = (cur_year - 1, cur_year + 12) if years is None else years
    birth_solar_year = res["calc_dt"].year

    def _active_dy_for(year):
        for dy in dy_list:
            if dy.getStartYear() <= year <= dy.getEndYear():
                return dy.getGanZhi()
        return None

    # 表一 · 四柱排盘：4列卡牌式（电脑4列、手机2x2，零横向截断！）
    col_names = ["年柱", "月柱", "日柱", "时柱"]
    col_roles = ["祖上 / 少年", "父母 / 门户", "自身 / 配偶", "子女 / 晚年"]
    pillar_cards = []
    for i in range(4):
        cg_pairs = " · ".join(f"{g}({s})" for g, s in zip(canggan[i], ss_zhi[i]))
        role_tag = '<span class="day-badge">日主</span>' if i == 2 else f'<span class="ss-top">{_esc(shishen[i])}</span>'
        card_cls = "pillar-card is-day" if i == 2 else "pillar-card"
        pillar_cards.append(
            f'<div class="{card_cls}">'
            f'<div class="pc-head"><span class="pc-name">{col_names[i]}</span><span class="pc-sub">{col_roles[i]}</span></div>'
            f'<div class="pc-ss">{role_tag}</div>'
            f'<div class="pc-gz">{_wx_char(gans[i], True)}{_wx_char(zhis[i], False)}</div>'
            f'<dl class="pc-meta">'
            f'<dt>藏干</dt><dd>{_esc(cg_pairs)}</dd>'
            f'<dt>纳音</dt><dd>{_esc(nayin[i])}</dd>'
            f'<dt>星运</dt><dd>{_esc(dishi[i])}</dd>'
            f'<dt>空亡</dt><dd>{_esc(xunkong[i])}</dd>'
            f'</dl>'
            f'</div>'
        )

    # 表二 · 大运总览（响应式精简卡片行，手机电脑都清晰）
    dy_cards = []
    for idx, dy in enumerate(dy_list, 1):
        sy_dy, ey_dy, age_dy, gz_dy = dy.getStartYear(), dy.getEndYear(), dy.getStartAge(), dy.getGanZhi()
        ss_dy = calc_shishen(rigan, gz_dy[0])
        dy_rel = [r.replace("流年", "大运") for r in analyze(pillars, None, gz_dy, quiet=True, xunkong=day_xunkong)["relations"]]
        is_cur_dy = (sy_dy <= cur_year <= ey_dy)
        cls = "dy-item is-current" if is_cur_dy else "dy-item"
        cur_pill = '<span class="now-pill">当前</span>' if is_cur_dy else ""
        dy_cards.append(
            f'<div class="{cls}">'
            f'<div class="dy-main">'
            f'<span class="dy-idx">第{idx}步</span>'
            f'<span class="dy-gz">{_wx_char(gz_dy[0], True)}{_wx_char(gz_dy[1], False)}</span>'
            f'<span class="dy-ss">{_esc(ss_dy)}</span>'
            f'<span class="dy-span">{age_dy}岁起（{sy_dy}.{qiyun_month:02d}–{ey_dy + 1}.{qiyun_month:02d}）{cur_pill}</span>'
            f'</div>'
            f'<div class="dy-rels">{_render_badges(dy_rel)}</div>'
            f'</div>'
        )

    # 表三 · 流年速览（响应式精简流年行）
    ln_cards = []
    for yr in range(y_start, y_end + 1):
        n60 = (yr - 4) % 60
        ln_gz = GAN[n60 % 10] + ZHI[n60 % 12]
        act_dy = _active_dy_for(yr)
        a = analyze(pillars, act_dy, ln_gz, quiet=True, xunkong=day_xunkong)
        is_cur_y = (yr == cur_year)
        cls = "ln-item is-current" if is_cur_y else "ln-item"
        now_mark = '<span class="now-pill">今年</span>' if is_cur_y else ""
        zhou_age = yr - birth_solar_year
        age_str = f"{zhou_age}周岁" if zhou_age >= 0 else ""
        ln_cards.append(
            f'<div class="{cls}">'
            f'<div class="ln-main">'
            f'<strong class="ln-yr">{yr}年{now_mark}</strong>'
            f'<span class="ln-gz">{_wx_char(ln_gz[0], True)}{_wx_char(ln_gz[1], False)}</span>'
            f'<span class="ln-ss">{_esc(a["shishen"])}</span>'
            f'<span class="ln-meta muted">{_esc(age_str)} · 大运 {_esc(act_dy or "—")}</span>'
            f'</div>'
            f'<div class="ln-rels">{_render_badges(a["relations"])}</div>'
            f'</div>'
        )

    # 五行计数条（附带清晰防误导提示）
    wx_bars = []
    for w in ("木", "火", "土", "金", "水"):
        c = wx_cnt[w]
        w_pct = (c / max_wx) * 100.0 if c > 0 else 0.0
        zero_note = ' <span class="wx-zero">0个</span>' if c == 0 else f' <span>{c}个</span>'
        wx_bars.append(
            f'<div class="wx-row">'
            f'<span class="wx-label" style="color:{WX_COLORS[w]}">{w}</span>'
            f'<div class="wx-track" aria-hidden="true"><div class="wx-fill" style="width:{w_pct:.1f}%;background:{WX_COLORS[w]}"></div></div>'
            f'<span class="wx-val">{zero_note}</span>'
            f'</div>'
        )

    sex_str = "男" if sex == 1 else "女"
    sect_str = "子初换日 (sect=1)" if sect == 1 else "子正换日 (sect=2)"
    loc_str = f"{place}（东经 {lon_used:.2f}°）" if (place and lon_used is not None) else (
        f"东经 {lon_used:.2f}°" if lon_used is not None else (place or "未提供")
    )
    solar_in_str = f"{y}-{abs(mo):02d}-{d:02d} {hh:02d}:{mi:02d}" + (
        "（农历闰月）" if (is_lunar and leap) else ("（农历）" if is_lunar else "（公历）")
    )
    notes_html = "".join(f"<li>{_esc(n)}</li>" for n in notes) if notes else "<li>未启用真太阳时校正</li>"
    ws_detail_html = "".join(f"<li>{_esc(line)}</li>" for line in ws_detail)
    gen_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    dst_banner = (
        '<div class="alert-dst" role="alert"><strong>夏令时告警：</strong>该日期处于中国夏令时期间（1986–1991），若按当时钟表时间记录，请加上 <code>--dst</code> 重新排盘。</div>'
        if dst_warning else ""
    )

    is_full = isinstance(analysis, dict) and bool(analysis)
    page_title_prefix = "子平八字完整报告" if is_full else "子平八字排盘看板"
    summary = (analysis.get("summary") or {}) if is_full else {}
    ladder_html = _render_dayun_ladder(
        dy_list, cur_year,
        curve_cfg=(analysis.get("dayun_curve") if is_full else None),
        rigan=rigan, total=total, tiaohou=tiaohou,
    )

    # 顶部4枚四柱印章
    seal_pills = "".join(
        f'<span class="seal-pill"><small>{col_names[i][0]}</small>{_esc(pillars[i])}</span>'
        for i in range(4)
    )

    # 专业排盘原数据区块（两个模式共用）
    pro_raw_html = f"""
    <section class="panel-card" aria-labelledby="h-pillars">
      <div class="sec-top">
        <h2 id="h-pillars">表一 · 四柱排盘</h2>
        <span class="chip-hard">引擎实算 · 硬数据</span>
      </div>
      <div class="pillar-grid">{"".join(pillar_cards)}</div>
      <div class="meta-strip">
        <span><strong>起运：</strong>{_esc(qiyun_str)}</span>
        <span><strong>农历：</strong>{_esc(lunar.toString())}（生肖{_esc(lunar.getYearShengXiao())}）</span>
        <span><strong>胎/命/身：</strong>{_esc(ec.getTaiYuan())} / {_esc(ec.getMingGong())} / {_esc(ec.getShenGong())}</span>
        <span><strong>口径：</strong>{_esc(sect_str)}</span>
      </div>
      <div class="tiaohou-line"><strong>调候提示：</strong>{_esc(tiaohou["note"])}</div>
      <div class="ss-line"><span class="muted">神煞（辅助）：</span>{ss_html}</div>
      <p class="tiny-note">注：{_esc(SHENSHA_NOTE)}</p>

      <details class="fold-pro">
        <summary>展开查看：真太阳时校算、双向旺衰量化明细（{total:+.1f} · {verdict}）与 8 字五行个数</summary>
        <div class="fold-body">
          <div class="fold-grid">
            <div>
              <h3>真太阳时与旺衰参考拆解</h3>
              <ul class="compact-ul">{notes_html}{ws_detail_html}</ul>
            </div>
            <div>
              <h3>五行个数统计（共 8 字）</h3>
              {"".join(wx_bars)}
              <p class="tiny-note">说明：这里仅统计四柱 8 个字的表面个数。某个五行是 0 个，不等于一定要补它；真正该补什么，以「寒暖与能量配比」里的喜用神为准。</p>
            </div>
          </div>
        </div>
      </details>
    </section>

    <section class="panel-card" aria-labelledby="h-dayun">
      <div class="sec-top">
        <h2 id="h-dayun">表二 · 大运总览（8步）</h2>
        <span class="chip-hard">每 10 年换一步</span>
      </div>
      <div class="dy-list">{"".join(dy_cards)}</div>
    </section>

    <section class="panel-card" aria-labelledby="h-liunian">
      <div class="sec-top">
        <h2 id="h-liunian">表三 · 流年速览（{y_start}–{y_end}）</h2>
        <span class="chip-hard">分级冲合信号</span>
      </div>
      <div class="ln-list">{"".join(ln_cards)}</div>
    </section>"""

    if is_full:
        # ── Tab 1: 一眼看懂 ──
        headline = summary.get("headline", "")
        stage_now = summary.get("stage_now", "")
        life_rhythm = summary.get("life_rhythm", "")
        points = summary.get("points", [])
        pts_li = "".join(f"<li>{_esc(p)}</li>" for p in points)
        climate_html = _render_climate_card(tiaohou, summary)

        tab1_html = f"""
        <section class="panel-card hero-block" aria-labelledby="h-overview">
          <div class="sec-top">
            <h2 id="h-overview">定性总览 · 30秒看懂自己</h2>
            <span class="chip-soft">大白话结论</span>
          </div>
          {f'<p class="hero-quote">{_esc(headline)}</p>' if headline else ''}
          <div class="kpi-duo">
            {f'<div class="kpi-box kpi-amber"><div class="kpi-k">你现在所处的阶段</div><div class="kpi-v">{_esc(stage_now)}</div></div>' if stage_now else ''}
            {f'<div class="kpi-box kpi-jade"><div class="kpi-k">一生大节奏</div><div class="kpi-v">{_esc(life_rhythm)}</div></div>' if life_rhythm else ''}
          </div>
          {climate_html}
        </section>

        <section class="panel-card" aria-labelledby="h-ladder">
          <div class="sec-top">
            <h2 id="h-ladder">人生 80 年运势阶梯图</h2>
            <span class="chip-soft">一眼看清哪段路最顺</span>
          </div>
          {ladder_html}
          {f'<div class="takeaway-box"><h3>三句核心提醒</h3><ul class="takeaway-ul">{pts_li}</ul></div>' if pts_li else ''}
        </section>"""

        # ── Tab 2: 未来节奏（红绿灯 + 可勾选防坑清单）──
        fc_cards = []
        for idx, fc in enumerate(analysis.get("forecasts") or [], 1):
            if not isinstance(fc, dict):
                continue
            yr, title, level = fc.get("year", ""), fc.get("title", ""), fc.get("level", "")
            if any(k in str(level) for k in ("防守", "高危", "大考", "预警", "红灯")):
                l_cls = "light-red"
            elif any(k in str(level) for k in ("利好", "推进", "绿灯")):
                l_cls = "light-green"
            else:
                l_cls = "light-amber"

            chk_html = ""
            if fc.get("checklist"):
                lis = []
                for j, txt in enumerate(fc["checklist"], 1):
                    cid = f"bazi-chk-{idx}-{j}"
                    lis.append(
                        f'<li class="chk-li">'
                        f'<input type="checkbox" id="{cid}" data-persist="{cid}">'
                        f'<label for="{cid}">{_esc(txt)}</label>'
                        f'</li>'
                    )
                chk_html = f'<div class="chk-wrap"><div class="chk-hd">可直接照做的行动与防坑清单</div><ul class="chk-ul">{"".join(lis)}</ul></div>'

            fc_cards.append(f"""
            <article class="fc-card {l_cls}">
              <div class="fc-top">
                <div>
                  <span class="fc-yr">{_esc(yr)}</span>
                  <h3>{_esc(title)}</h3>
                </div>
                <span class="light-pill {l_cls}">{_esc(level or "重点关注")}</span>
              </div>
              {f'<p class="fc-desc">{_esc(fc.get("nature", ""))}</p>' if fc.get("nature") else ''}
              <div class="fc-meta">
                {f'<div><span>重点落在：</span>{_esc(fc.get("main_type", ""))}</div>' if fc.get("main_type") else ''}
                {f'<div><span>可能发生：</span>{_esc(fc.get("candidates", ""))}</div>' if fc.get("candidates") else ''}
                {f'<div><span>把握程度：</span>{_esc(fc.get("confidence", ""))}</div>' if fc.get("confidence") else ''}
              </div>
              {chk_html}
              {f'<p class="falsify-line"><strong>怎么算不准（反证条件）：</strong>{_esc(fc.get("falsification", ""))}</p>' if fc.get("falsification") else ''}
            </article>""")

        tab2_html = f"""
        <section class="panel-card" aria-labelledby="h-forecasts">
          <div class="sec-top">
            <h2 id="h-forecasts">未来可证伪预测与防护清单</h2>
            <span class="chip-soft">勾选进度自动保存在本机</span>
          </div>
          <div class="fc-stack">{"".join(fc_cards) or '<p class="muted">暂无未来预测数据</p>'}</div>
        </section>"""

        # ── Tab 3: 生活、合盘与日常补益（手风琴折叠卡 + 合盘双栏 + 补益）──
        dim_cards = []
        for idx, item in enumerate(analysis.get("dimensions") or []):
            if not isinstance(item, dict):
                continue
            open_attr = " open" if idx < 2 else ""
            dim_cards.append(f"""
            <details class="acc-card"{open_attr}>
              <summary class="acc-sum">
                <span class="acc-title">{_esc(item.get("title", ""))}</span>
                <span class="acc-preview">{_esc(item.get("plain", ""))}</span>
              </summary>
              <div class="acc-body">
                <div class="tri-grid">
                  {f'<div class="tri-box tri-good"><div class="tri-k">你的优势</div><div class="tri-v">{_esc(item.get("gain", ""))}</div></div>' if item.get("gain") else ''}
                  {f'<div class="tri-box tri-bad"><div class="tri-k">容易踩的坑</div><div class="tri-v">{_esc(item.get("risk", ""))}</div></div>' if item.get("risk") else ''}
                  {f'<div class="tri-box tri-when"><div class="tri-k">什么时候最明显</div><div class="tri-v">{_esc(item.get("trigger", ""))}</div></div>' if item.get("trigger") else ''}
                </div>
                {f'<p class="basis-line">命理依据：{_esc(item.get("basis", ""))}</p>' if item.get("basis") else ''}
              </div>
            </details>""")

        rel_cards = []
        for rl in analysis.get("relations") or []:
            if not isinstance(rl, dict):
                continue
            syn_li = "".join(f"<li>{_esc(x)}</li>" for x in rl.get("synergy", []))
            fric_li = "".join(f"<li>{_esc(x)}</li>" for x in rl.get("friction", []))
            rel_cards.append(f"""
            <article class="rel-card">
              <div class="rel-top">
                <h3>{_esc(rl.get("person", ""))}</h3>
                {f'<span class="rel-gz">{_esc(rl.get("pillars", ""))}</span>' if rl.get("pillars") else ''}
              </div>
              <div class="rel-duo">
                {f'<div class="rel-col col-good"><h4>合拍与互补</h4><ul>{syn_li}</ul></div>' if syn_li else ''}
                {f'<div class="rel-col col-warn"><h4>磨合与注意点</h4><ul>{fric_li}</ul></div>' if fric_li else ''}
              </div>
              {f'<p class="rel-adv"><strong>相处与分工建议：</strong>{_esc(rl.get("advice", ""))}</p>' if rl.get("advice") else ''}
            </article>""")

        rem_cards = []
        for rm in analysis.get("remedies") or []:
            if not isinstance(rm, dict):
                continue
            li = "".join(f"<li>{_esc(x)}</li>" for x in rm.get("items", []))
            rem_cards.append(f'<div class="rem-card"><h3>{_esc(rm.get("category", ""))}</h3><ul>{li}</ul></div>')

        tab3_html = f"""
        <section class="panel-card" aria-labelledby="h-dims">
          <div class="sec-top">
            <h2 id="h-dims">分项推演 · 点开看具体场景</h2>
            <span class="chip-soft">优势与踩坑并列</span>
          </div>
          <div class="acc-stack">{"".join(dim_cards)}</div>
        </section>
        {f'<section class="panel-card" aria-labelledby="h-rels"><div class="sec-top"><h2 id="h-rels">合盘与家人对照</h2><span class="chip-soft">互补与分工</span></div><div class="rel-stack">{"".join(rel_cards)}</div></section>' if rel_cards else ''}
        {f'<section class="panel-card" aria-labelledby="h-rems"><div class="sec-top"><h2 id="h-rems">日常补益与趋避落地</h2><span class="chip-soft">衣食住行照着做</span></div><div class="rem-grid">{"".join(rem_cards)}</div></section>' if rem_cards else ''}"""

        # ── Tab 4: 过往对账 & 专业排盘原数据 ──
        val_cards = []
        for v in analysis.get("validations") or []:
            if not isinstance(v, dict):
                continue
            val_cards.append(
                f'<article class="val-card">'
                f'<div class="val-top"><strong>{_esc(v.get("year", ""))}</strong>{_acc_badge(v.get("accuracy", ""))}</div>'
                f'<div class="val-actual">{_esc(v.get("actual", ""))}</div>'
                f'<div class="val-note">{_esc(v.get("note", ""))}</div>'
                f'<div class="val-sig">对应信号：{_esc(v.get("signal", ""))}</div>'
                f'</article>'
            )

        val_sec = (
            f'<section class="panel-card" aria-labelledby="h-vals">'
            f'<div class="sec-top"><h2 id="h-vals">历史事件校验对账（事后核对）</h2><span class="chip-soft">准的说准 · 弱信号直认</span></div>'
            f'<div class="val-grid">{"".join(val_cards)}</div>'
            f'</section>'
        ) if val_cards else ""

        tab4_html = val_sec + pro_raw_html

        main_content = f"""
        <div class="tab-bar" role="tablist" aria-label="报告内容分区">
          <button type="button" role="tab" id="tab-1" aria-selected="true" aria-controls="panel-1" class="tab-btn is-active">一眼看懂</button>
          <button type="button" role="tab" id="tab-2" aria-selected="false" aria-controls="panel-2" class="tab-btn">未来节奏</button>
          <button type="button" role="tab" id="tab-3" aria-selected="false" aria-controls="panel-3" class="tab-btn">生活与合盘</button>
          <button type="button" role="tab" id="tab-4" aria-selected="false" aria-controls="panel-4" class="tab-btn">对账与原盘</button>
        </div>

        <div id="panel-1" role="tabpanel" aria-labelledby="tab-1" class="tab-panel is-active">{tab1_html}</div>
        <div id="panel-2" role="tabpanel" aria-labelledby="tab-2" class="tab-panel" hidden>{tab2_html}</div>
        <div id="panel-3" role="tabpanel" aria-labelledby="tab-3" class="tab-panel" hidden>{tab3_html}</div>
        <div id="panel-4" role="tabpanel" aria-labelledby="tab-4" class="tab-panel" hidden>{tab4_html}</div>"""
    else:
        # 基础硬数据看板模式（不传 analysis）
        main_content = f"""
        <section class="panel-card" aria-labelledby="h-ladder">
          <div class="sec-top">
            <h2 id="h-ladder">8 步大运参考走势</h2>
            <span class="chip-hard">启发式示意</span>
          </div>
          {ladder_html}
        </section>
        {pro_raw_html}"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title_prefix} · {_esc(name)}</title>
<style>
  :root {{
    --bg: #f6f3ec;
    --card: #ffffff;
    --soft: #faf8f3;
    --ink: #181a1f;
    --muted: #646b78;
    --line: #e7e1d5;
    --accent: #b83b2a;
    --accent-soft: #fdf2f0;
    --jade: #1f6f54;
    --jade-soft: #eef8f4;
    --amber: #b46914;
    --amber-soft: #fef7eb;
    --blue: #255d8a;
    --blue-soft: #eff6fb;
    --shadow: 0 4px 18px rgba(24, 26, 31, 0.05);
  }}
  body.dark-mode {{
    --bg: #111318;
    --card: #191d25;
    --soft: #141820;
    --ink: #f1f5f9;
    --muted: #94a3b8;
    --line: #2a3140;
    --accent: #e06c58;
    --accent-soft: #2b1a18;
    --jade: #4ade80;
    --jade-soft: #11261e;
    --amber: #fbbf24;
    --amber-soft: #292112;
    --blue: #60a5fa;
    --blue-soft: #132133;
    --shadow: none;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 16px 14px 48px;
    background: var(--bg);
    color: var(--ink);
    font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans SC", system-ui, -apple-system, sans-serif;
    font-size: 15px;
    line-height: 1.65;
    -webkit-font-smoothing: antialiased;
  }}
  .skip-link {{
    position: absolute; left: -9999px; top: 8px;
    background: var(--accent); color: #fff; padding: 8px 14px; border-radius: 8px; text-decoration: none; z-index: 99;
  }}
  .skip-link:focus {{ left: 14px; }}
  .wrap {{ max-width: 920px; margin: 0 auto; }}

  /* 顶部新中式名片头 */
  .hero-header {{
    background: linear-gradient(135deg, #231c18 0%, #4b251c 56%, #7d3424 100%);
    color: #fffaf2;
    border-radius: 18px;
    padding: 20px 22px;
    margin-bottom: 14px;
    box-shadow: 0 10px 28px rgba(75, 37, 28, 0.18);
  }}
  .hh-top {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
    margin-bottom: 14px;
  }}
  .hh-title h1 {{
    margin: 0 0 4px;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 0.5px;
  }}
  .hh-sub {{ font-size: 13px; opacity: 0.85; }}
  .hh-tools {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
  .util-btn {{
    appearance: none;
    border: 1px solid rgba(255,255,255,0.28);
    background: rgba(255,255,255,0.12);
    color: #fffaf2;
    padding: 5px 10px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }}
  .util-btn:hover, .util-btn:focus {{ background: rgba(255,255,255,0.24); outline: 2px solid #fde68a; outline-offset: 1px; }}
  .copy-msg {{ font-size: 12px; color: #fde68a; font-weight: 600; }}
  .seal-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
  }}
  .seal-pill {{
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 7px 6px;
    border-radius: 10px;
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.2);
    font-family: "Songti SC", "STSong", "SimSun", Georgia, serif;
    font-size: 17px;
    font-weight: 700;
    letter-spacing: 2px;
  }}
  .seal-pill small {{
    font-family: sans-serif;
    font-size: 11px;
    opacity: 0.78;
    letter-spacing: 0;
  }}

  /* 4 标签页导航 */
  .tab-bar {{
    position: sticky;
    top: 8px;
    z-index: 40;
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 6px;
    padding: 6px;
    margin-bottom: 16px;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
    box-shadow: var(--shadow);
  }}
  .tab-btn {{
    appearance: none;
    border: none;
    background: transparent;
    color: var(--muted);
    padding: 10px 6px;
    border-radius: 10px;
    font-size: 14px;
    font-weight: 700;
    cursor: pointer;
    transition: background 0.15s ease, color 0.15s ease;
  }}
  .tab-btn:hover {{ color: var(--ink); background: var(--soft); }}
  .tab-btn.is-active {{
    background: var(--accent);
    color: #fff;
    box-shadow: 0 3px 10px rgba(184, 59, 42, 0.25);
  }}
  .tab-btn:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}

  /* 通用卡片 */
  .panel-card {{
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 20px 20px;
    margin-bottom: 16px;
    box-shadow: var(--shadow);
  }}
  .sec-top {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 14px;
  }}
  h2 {{ margin: 0; font-size: 17px; font-weight: 700; color: var(--ink); }}
  h3 {{ margin: 0 0 6px; font-size: 15.5px; color: var(--ink); }}
  h4 {{ margin: 0 0 6px; font-size: 13.5px; color: var(--accent); }}
  .chip-soft, .chip-hard {{
    font-size: 11.5px; font-weight: 600; padding: 3px 10px; border-radius: 999px;
  }}
  .chip-soft {{ background: var(--accent-soft); color: var(--accent); }}
  .chip-hard {{ background: var(--soft); color: var(--muted); border: 1px solid var(--line); }}

  /* Tab 1: 一眼看懂 */
  .hero-quote {{
    margin: 0 0 14px;
    padding: 14px 16px;
    border-radius: 12px;
    background: var(--accent-soft);
    border-left: 4px solid var(--accent);
    font-size: 15.5px;
    font-weight: 700;
    line-height: 1.65;
  }}
  .kpi-duo {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 10px;
    margin-bottom: 16px;
  }}
  .kpi-box {{
    padding: 12px 14px;
    border-radius: 12px;
    border: 1px solid var(--line);
    background: var(--soft);
  }}
  .kpi-amber {{ border-top: 3px solid var(--amber); }}
  .kpi-jade  {{ border-top: 3px solid var(--jade); }}
  .kpi-k {{ font-size: 12px; color: var(--muted); font-weight: 600; margin-bottom: 4px; }}
  .kpi-v {{ font-size: 14.5px; font-weight: 700; }}

  .climate-box {{
    padding: 14px 16px;
    border-radius: 12px;
    background: var(--soft);
    border: 1px solid var(--line);
  }}
  .climate-top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 8px; }}
  .climate-title {{ font-weight: 700; font-size: 14.5px; }}
  .climate-sub {{ font-size: 12.5px; color: var(--muted); }}
  .thermo-track {{
    position: relative; height: 10px; border-radius: 999px;
    background: linear-gradient(90deg, #2b6cb0 0%, #e2e8f0 50%, #c53030 100%);
    margin: 8px 0 6px;
  }}
  .thermo-dot {{
    position: absolute; top: -4px; width: 18px; height: 18px; margin-left: -9px;
    border-radius: 50%; background: var(--ink); border: 3px solid #fff;
    box-shadow: 0 2px 6px rgba(0,0,0,0.3);
  }}
  .thermo-scale {{ display: flex; justify-content: space-between; font-size: 11.5px; color: var(--muted); margin-bottom: 8px; }}
  .climate-desc {{ margin: 0 0 12px; font-size: 13.5px; color: var(--muted); }}
  .energy-duo {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 10px; }}
  .energy-card {{ padding: 11px 13px; border-radius: 10px; font-size: 13.5px; }}
  .energy-good {{ background: var(--jade-soft); border: 1px solid rgba(31,111,84,0.22); }}
  .energy-bad  {{ background: var(--blue-soft); border: 1px solid rgba(37,93,138,0.22); }}
  .energy-k {{ font-size: 12.5px; font-weight: 700; margin-bottom: 6px; }}
  .energy-good .energy-k {{ color: var(--jade); }}
  .energy-bad .energy-k {{ color: var(--blue); }}
  .energy-card ul {{ margin: 0; padding-left: 18px; }}
  .energy-card li {{ margin-bottom: 3px; }}

  /* 竖向人生阶梯图 */
  .ladder-list {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 9px; }}
  .ladder-row {{
    display: grid;
    grid-template-columns: 128px 1fr 122px;
    align-items: center;
    gap: 10px;
    padding: 9px 12px;
    border-radius: 10px;
    background: var(--soft);
    border: 1px solid var(--line);
  }}
  .ladder-row.is-current {{
    background: var(--amber-soft);
    border-color: var(--amber);
    box-shadow: 0 2px 10px rgba(180, 105, 20, 0.12);
  }}
  .lad-left {{ display: flex; flex-direction: column; line-height: 1.3; }}
  .lad-age {{ font-weight: 700; font-size: 14px; }}
  .lad-yr {{ font-size: 11.5px; color: var(--muted); }}
  .lad-bar-bg {{ height: 12px; border-radius: 999px; background: rgba(128,128,128,0.14); overflow: hidden; }}
  .lad-bar-fill {{ height: 100%; border-radius: 999px; }}
  .bar-high {{ background: linear-gradient(90deg, #e07a38, #b83b2a); }}
  .bar-mid  {{ background: linear-gradient(90deg, #d69e2e, #b46914); }}
  .bar-low  {{ background: linear-gradient(90deg, #64748b, #475569); }}
  .lad-right {{ display: flex; flex-direction: column; align-items: flex-end; gap: 3px; text-align: right; }}
  .lad-tag {{ font-size: 13px; font-weight: 700; }}
  .cur-chip {{ font-size: 10.5px; font-weight: 700; padding: 1px 7px; border-radius: 999px; background: var(--amber); color: #fff; }}
  @media (max-width: 600px) {{
    .ladder-row {{ grid-template-columns: 1fr auto; gap: 6px 10px; }}
    .lad-mid {{ grid-column: 1 / -1; order: 3; }}
    .lad-right {{ flex-direction: row; align-items: center; }}
  }}

  .takeaway-box {{
    margin-top: 16px;
    padding: 13px 16px;
    border-radius: 12px;
    background: var(--soft);
    border: 1px solid var(--line);
  }}
  .takeaway-ul {{ margin: 6px 0 0; padding-left: 18px; font-size: 14px; }}
  .takeaway-ul li {{ margin-bottom: 5px; }}

  /* Tab 2: 红绿灯预测卡片 */
  .fc-stack {{ display: grid; gap: 14px; }}
  .fc-card {{
    padding: 16px 18px;
    border-radius: 14px;
    background: var(--soft);
    border: 1px solid var(--line);
    border-left-width: 5px;
  }}
  .fc-card.light-red   {{ border-left-color: #dc2626; }}
  .fc-card.light-green {{ border-left-color: #16a34a; }}
  .fc-card.light-amber {{ border-left-color: #d97706; }}
  .fc-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 8px; }}
  .fc-yr {{ font-size: 12.5px; font-weight: 700; color: var(--muted); display: block; }}
  .light-pill {{ padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; white-space: nowrap; }}
  .light-pill.light-red   {{ background: #fee2e2; color: #991b1b; }}
  .light-pill.light-green {{ background: #dcfce7; color: #166534; }}
  .light-pill.light-amber {{ background: #fef3c7; color: #92400e; }}
  .fc-desc {{ margin: 0 0 10px; font-size: 14.5px; }}
  .fc-meta {{ display: grid; gap: 4px; font-size: 13.5px; color: var(--muted); margin-bottom: 10px; }}
  .fc-meta span {{ color: var(--ink); font-weight: 600; }}
  .chk-wrap {{ padding: 12px 14px; border-radius: 10px; background: var(--card); border: 1px solid var(--line); margin-bottom: 10px; }}
  .chk-hd {{ font-size: 13px; font-weight: 700; color: var(--accent); margin-bottom: 8px; }}
  .chk-ul {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 7px; }}
  .chk-li {{ display: flex; align-items: flex-start; gap: 9px; font-size: 14px; }}
  .chk-li input {{ margin-top: 4px; width: 17px; height: 17px; accent-color: var(--accent); cursor: pointer; }}
  .chk-li input:checked + label {{ text-decoration: line-through; opacity: 0.6; }}
  .chk-li label {{ cursor: pointer; }}
  .falsify-line {{ margin: 0; font-size: 12.5px; color: var(--muted); }}

  /* Tab 3: 手风琴 & 合盘 & 补益 */
  .acc-stack {{ display: grid; gap: 10px; }}
  .acc-card {{
    border: 1px solid var(--line);
    border-radius: 12px;
    background: var(--soft);
    overflow: hidden;
  }}
  .acc-sum {{
    list-style: none;
    padding: 13px 16px;
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }}
  .acc-sum::-webkit-details-marker {{ display: none; }}
  .acc-title {{ font-size: 15px; font-weight: 700; color: var(--ink); display: flex; justify-content: space-between; align-items: center; }}
  .acc-title::after {{ content: "+"; font-size: 18px; color: var(--accent); font-weight: 400; }}
  .acc-card[open] .acc-title::after {{ content: "−"; }}
  .acc-preview {{ font-size: 13.5px; color: var(--muted); }}
  .acc-body {{ padding: 0 16px 14px; border-top: 1px dashed var(--line); padding-top: 12px; }}
  .tri-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }}
  .tri-box {{ padding: 10px 12px; border-radius: 10px; font-size: 13.5px; }}
  .tri-good {{ background: var(--jade-soft); }}
  .tri-bad  {{ background: var(--accent-soft); }}
  .tri-when {{ background: var(--blue-soft); }}
  .tri-k {{ font-size: 12px; font-weight: 700; margin-bottom: 4px; opacity: 0.85; }}
  .basis-line {{ margin: 10px 0 0; font-size: 12px; color: var(--muted); }}

  .rel-stack {{ display: grid; gap: 12px; }}
  .rel-card {{ padding: 15px 16px; border-radius: 12px; background: var(--soft); border: 1px solid var(--line); }}
  .rel-top {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 10px; }}
  .rel-gz {{ font-size: 12.5px; font-weight: 700; padding: 3px 9px; border-radius: 6px; background: var(--card); border: 1px solid var(--line); }}
  .rel-duo {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin-bottom: 10px; }}
  .rel-col ul {{ margin: 0; padding-left: 18px; font-size: 13.5px; }}
  .rel-col li {{ margin-bottom: 4px; }}
  .rel-adv {{ margin: 0; font-size: 13.5px; padding-top: 8px; border-top: 1px dashed var(--line); }}

  .rem-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }}
  .rem-card {{ padding: 14px 16px; border-radius: 12px; background: var(--soft); border: 1px solid var(--line); }}
  .rem-card ul {{ margin: 6px 0 0; padding-left: 18px; font-size: 13.5px; }}
  .rem-card li {{ margin-bottom: 5px; }}

  /* Tab 4: 历史对账卡片 + 4列卡牌式四柱 */
  .val-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 10px; }}
  .val-card {{ padding: 12px 14px; border-radius: 12px; background: var(--soft); border: 1px solid var(--line); }}
  .val-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }}
  .val-actual {{ font-size: 14px; font-weight: 700; margin-bottom: 4px; }}
  .val-note {{ font-size: 13px; color: var(--muted); margin-bottom: 6px; }}
  .val-sig {{ font-size: 11.5px; color: var(--muted); padding-top: 5px; border-top: 1px dashed var(--line); }}
  .acc-pill {{ padding: 2px 8px; border-radius: 999px; font-size: 11.5px; font-weight: 700; }}
  .acc-exact {{ background: #dcfce7; color: #166534; }}
  .acc-type  {{ background: #dbeafe; color: #1e40af; }}
  .acc-part  {{ background: #fef3c7; color: #92400e; }}
  .acc-miss  {{ background: #fee2e2; color: #991b1b; }}
  .acc-na    {{ background: #f3f4f6; color: #4b5563; }}

  .pillar-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin-bottom: 14px;
  }}
  @media (max-width: 680px) {{
    .pillar-grid {{ grid-template-columns: repeat(2, 1fr); }}
  }}
  .pillar-card {{
    padding: 12px 12px;
    border-radius: 12px;
    background: var(--soft);
    border: 1px solid var(--line);
    text-align: center;
  }}
  .pillar-card.is-day {{
    border-color: var(--accent);
    background: var(--accent-soft);
  }}
  .pc-head {{ display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); margin-bottom: 6px; }}
  .pc-name {{ font-weight: 700; color: var(--ink); }}
  .pc-ss {{ margin-bottom: 4px; font-size: 12.5px; font-weight: 700; }}
  .day-badge {{ display: inline-block; padding: 1px 8px; border-radius: 999px; background: var(--accent); color: #fff; font-size: 11.5px; }}
  .pc-gz {{
    font-family: "Songti SC", "STSong", "SimSun", Georgia, serif;
    font-size: 30px;
    font-weight: 700;
    letter-spacing: 4px;
    margin: 6px 0 10px;
  }}
  .pc-meta {{
    display: grid;
    grid-template-columns: 36px 1fr;
    gap: 3px 6px;
    margin: 0;
    text-align: left;
    font-size: 12px;
    border-top: 1px dashed var(--line);
    padding-top: 8px;
  }}
  .pc-meta dt {{ color: var(--muted); }}
  .pc-meta dd {{ margin: 0; word-break: break-word; }}

  .meta-strip {{
    display: flex; flex-wrap: wrap; gap: 6px 16px;
    font-size: 13px; padding: 10px 12px; border-radius: 10px; background: var(--soft); margin-bottom: 10px;
  }}
  .tiaohou-line {{
    padding: 10px 12px; border-radius: 10px; border-left: 4px solid var(--accent);
    background: var(--soft); font-size: 13.5px; margin-bottom: 10px;
  }}
  .ss-line {{ display: flex; flex-wrap: wrap; gap: 6px 10px; font-size: 13px; margin-bottom: 4px; }}
  .ss-chip {{ padding: 2px 8px; border-radius: 6px; background: var(--soft); border: 1px solid var(--line); }}
  .tiny-note {{ margin: 4px 0 10px; font-size: 12px; color: var(--muted); }}

  .fold-pro {{
    margin-top: 10px;
    border: 1px dashed var(--line);
    border-radius: 10px;
    padding: 10px 14px;
    background: var(--soft);
  }}
  .fold-pro summary {{ cursor: pointer; font-size: 13px; font-weight: 700; color: var(--muted); }}
  .fold-body {{ margin-top: 12px; }}
  .fold-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }}
  .compact-ul {{ margin: 6px 0 0; padding-left: 18px; font-size: 12.5px; color: var(--muted); }}
  .wx-row {{ display: grid; grid-template-columns: 24px 1fr 44px; align-items: center; gap: 8px; margin-bottom: 7px; font-size: 13px; }}
  .wx-label {{ font-weight: 700; text-align: center; }}
  .wx-track {{ height: 9px; border-radius: 999px; background: rgba(128,128,128,0.16); overflow: hidden; }}
  .wx-fill {{ height: 100%; border-radius: 999px; }}
  .wx-val {{ text-align: right; font-weight: 600; font-size: 12.5px; }}
  .wx-zero {{ color: var(--muted); }}

  .dy-list, .ln-list {{ display: grid; gap: 8px; }}
  .dy-item, .ln-item {{
    padding: 10px 12px;
    border-radius: 10px;
    background: var(--soft);
    border: 1px solid var(--line);
  }}
  .dy-item.is-current, .ln-item.is-current {{ background: var(--amber-soft); border-color: var(--amber); }}
  .dy-main, .ln-main {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; margin-bottom: 5px; font-size: 13.5px; }}
  .dy-idx {{ font-size: 12px; color: var(--muted); font-weight: 600; }}
  .dy-gz, .ln-gz {{ font-family: "Songti SC", "STSong", serif; font-size: 17px; font-weight: 700; letter-spacing: 2px; }}
  .dy-ss, .ln-ss {{ font-size: 12.5px; padding: 1px 7px; border-radius: 6px; background: var(--card); border: 1px solid var(--line); font-weight: 600; }}
  .now-pill {{ display: inline-block; margin-left: 4px; padding: 1px 6px; border-radius: 4px; background: var(--amber); color: #fff; font-size: 11px; font-weight: 700; }}
  .dy-rels, .ln-rels {{ line-height: 1.85; }}

  .badge {{ display: inline-block; padding: 1px 7px; margin: 1px 3px 1px 0; border-radius: 5px; font-size: 12px; border: 1px solid transparent; }}
  .badge-critical {{ background: #7f1d1d; color: #fff; font-weight: 700; }}
  .badge-clash {{ background: #fef2f2; color: #b91c1c; border-color: #fecaca; font-weight: 600; }}
  .badge-combo {{ background: #f3e8ff; color: #6b21a8; border-color: #e9d5ff; font-weight: 600; }}
  .badge-strong {{ background: #eff6ff; color: #1d4ed8; border-color: #bfdbfe; font-weight: 600; }}
  .badge-fuyin {{ background: #fff7ed; color: #c2410c; border-color: #fed7aa; }}
  .badge-harm  {{ background: #fefce8; color: #854d0e; border-color: #fef08a; }}
  .badge-he    {{ background: #ecfdf5; color: #047857; border-color: #a7f3d0; }}
  .badge-neutral {{ background: #f3f4f6; color: #374151; border-color: #e5e7eb; }}
  .alert-dst {{ background: #fef2f2; border: 1px solid #fca5a5; color: #991b1b; padding: 10px 14px; border-radius: 10px; margin-bottom: 14px; font-size: 13px; }}
  .muted {{ color: var(--muted); }}
  .footer {{ color: var(--muted); font-size: 12px; padding: 8px 4px 0; line-height: 1.6; text-align: center; }}

  @media print {{
    body {{ background: #fff; padding: 0; }}
    .tab-bar, .hh-tools, .skip-link {{ display: none !important; }}
    .tab-panel {{ display: block !important; }}
    .panel-card {{ box-shadow: none; break-inside: avoid; }}
  }}
</style>
</head>
<body>
<a class="skip-link" href="#main-content">跳到报告正文</a>
<div class="wrap">

  <header class="hero-header">
    <div class="hh-top">
      <div class="hh-title">
        <h1>{page_title_prefix} · {_esc(name)}（{sex_str}）</h1>
        <div class="hh-sub">{_esc(solar_in_str)} · {_esc(loc_str)} · 生成于 {_esc(gen_time)}</div>
      </div>
      <div class="hh-tools">
        <button type="button" class="util-btn" id="btn-dark" aria-pressed="false">深色模式</button>
        <button type="button" class="util-btn" id="btn-copy">一键复制纯文本</button>
        <button type="button" class="util-btn" id="btn-print">打印 / PDF</button>
        <span class="copy-msg" id="copy-status" aria-live="polite"></span>
      </div>
    </div>
    <div class="seal-row" aria-label="四柱八字">{seal_pills}</div>
  </header>

  {dst_banner}

  <main id="main-content">
    {main_content}
  </main>

  <footer class="footer">
    硬排盘数据由本地引擎 <code>paipan.py</code> 与 <code>liunian.py</code> 实算生成；历史对账属事后核对，未来预测均附带反证条件。
  </footer>

</div>
<script>
(function() {{
  // 标签页切换（支持键盘左右键与读屏 ARIA 状态同步）
  var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
  function activateTab(btn) {{
    tabs.forEach(function(t) {{
      var active = (t === btn);
      t.setAttribute("aria-selected", active ? "true" : "false");
      t.classList.toggle("is-active", active);
      var pid = t.getAttribute("aria-controls");
      var panel = pid ? document.getElementById(pid) : null;
      if (panel) {{
        panel.hidden = !active;
        panel.classList.toggle("is-active", active);
      }}
    }});
  }}
  tabs.forEach(function(btn, idx) {{
    btn.addEventListener("click", function() {{ activateTab(btn); }});
    btn.addEventListener("keydown", function(e) {{
      if (e.key === "ArrowRight") {{ e.preventDefault(); var n = tabs[(idx + 1) % tabs.length]; n.focus(); activateTab(n); }}
      if (e.key === "ArrowLeft")  {{ e.preventDefault(); var p = tabs[(idx - 1 + tabs.length) % tabs.length]; p.focus(); activateTab(p); }}
    }});
  }});

  // 深色模式切换
  var darkBtn = document.getElementById("btn-dark");
  if (darkBtn) {{
    darkBtn.addEventListener("click", function() {{
      var on = document.body.classList.toggle("dark-mode");
      darkBtn.setAttribute("aria-pressed", on ? "true" : "false");
    }});
  }}

  // 打印
  var printBtn = document.getElementById("btn-print");
  if (printBtn) {{
    printBtn.addEventListener("click", function() {{ window.print(); }});
  }}

  // 防坑清单本地记忆勾选
  var chks = document.querySelectorAll('input[data-persist]');
  chks.forEach(function(cb) {{
    var key = "ziping_" + cb.getAttribute("data-persist");
    try {{
      if (localStorage.getItem(key) === "1") cb.checked = true;
      cb.addEventListener("change", function() {{
        try {{ localStorage.setItem(key, cb.checked ? "1" : "0"); }} catch (e) {{}}
      }});
    }} catch (e) {{}}
  }});

  // 一键复制全部纯文本（跨所有标签页提取）
  var copyBtn = document.getElementById("btn-copy");
  var statusEl = document.getElementById("copy-status");
  if (copyBtn) {{
    copyBtn.addEventListener("click", function() {{
      var panels = document.querySelectorAll(".tab-panel");
      var parts = [];
      if (panels.length) {{
        panels.forEach(function(p) {{
          var wasHidden = p.hidden;
          p.hidden = false;
          parts.push(p.innerText.trim());
          p.hidden = wasHidden;
        }});
      }} else {{
        var mainEl = document.getElementById("main-content");
        if (mainEl) parts.push(mainEl.innerText.trim());
      }}
      var text = parts.join("\\n\\n").replace(/\\n{{3,}}/g, "\\n\\n").trim();
      function done(msg) {{
        if (statusEl) statusEl.textContent = msg;
        setTimeout(function() {{ if (statusEl) statusEl.textContent = ""; }}, 2500);
      }}
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).then(function() {{ done("已复制纯文本"); }}, function() {{ done("复制失败"); }});
      }} else {{
        var ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try {{ document.execCommand("copy"); done("已复制纯文本"); }} catch (e) {{ done("复制失败"); }}
        document.body.removeChild(ta);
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
    p = argparse.ArgumentParser(description="子平八字离线单页 HTML 看板与完整可视化报告生成器")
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
    p.add_argument("--analysis", default="", help="可选：软判断 JSON 文件路径，用于生成4标签页完整可视化报告")
    p.add_argument("--out", required=True, help="输出 HTML 文件路径")
    args = p.parse_args()

    y, mo, d = (int(x) for x in args.date.split("-"))
    hh, mi = (int(x) for x in args.time.split(":"))
    years = _parse_years(args.years)

    analysis_data = None
    if args.analysis:
        analysis_data = json.loads(Path(args.analysis).read_text(encoding="utf-8"))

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
    mode = "完整可视化报告" if analysis_data else "硬数据看板"
    print(f"已生成 HTML {mode}: {out_path} ({len(doc.encode('utf-8'))} 字节)")


if __name__ == "__main__":
    main()
