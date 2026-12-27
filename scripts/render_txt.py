# -*- coding: utf-8 -*-
"""
子平八字纯文本排盘骨架生成器  render_txt.py
===========================================
严格复用 paipan.py 与 liunian.py 的计算结果（单一事实源，零 Markdown 符号）。
生成“硬排盘数据 + 留白定性槽位”的 UTF-8 纯文本 `.txt` 文件，方便直接交付或二次补全。

用法示例:
  python -X utf8 render_txt.py --date 1992-05-20 --time 10:30 --place 北京 --sex 1 --name 示例男命 --years 2025-2038 --out report.txt
  python -X utf8 render_txt.py --date 1995-08-12 --time-range 13:00-14:00 --place 上海 --sex 0 --name 示例女命 --out report.txt
"""
import argparse
import datetime
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from paipan import (
    GAN, ZHI, WX_GAN,
    SHENSHA_NOTE,
    paipan, paipan_lunar, scan_time_range, shensha, changsheng, sizhu_month,
)
from liunian import analyze, calc_shishen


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


def _parse_hm(spec):
    hh, mi = (int(x) for x in spec.split(":"))
    return hh, mi


def build_txt(
    y, mo, d, hh=None, mi=None,
    sex=1, lon=None, name="命主", place="",
    years=None, tz=8.0, dst=False, sect=1,
    is_lunar=False, leap=False,
    time_range=None,
):
    range_report = None
    if time_range:
        start_s, end_s = (x.strip() for x in time_range.split("-"))
        h1, m1 = _parse_hm(start_s)
        h2, m2 = _parse_hm(end_s)
        range_report = scan_time_range(
            y, mo, d, start_s, end_s,
            sex=sex, lon=lon, place=place, tz=tz, dst=dst, sect=sect,
            is_lunar=is_lunar, leap=leap,
        )
        mid_min = ((h1 * 60 + m1) + (h2 * 60 + m2)) // 2
        hh, mi = mid_min // 60, mid_min % 60

    if hh is None or mi is None:
        raise ValueError("必须提供出生时间 (hh, mi) 或 time_range")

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
    day_xunkong = xunkong[2]

    verdict = "偏旺" if total > 15 else ("偏弱" if total < -15 else "中和")
    sex_str = "男" if sex == 1 else "女"
    sect_str = "子初换日 (sect=1)" if sect == 1 else "子正换日 (sect=2)"
    loc_str = f"{place}（东经 {lon_used:.2f}°）" if (place and lon_used is not None) else (
        f"东经 {lon_used:.2f}°" if lon_used is not None else (place or "未提供（未做真太阳时校正）")
    )
    in_time_str = f"{y}-{abs(mo):02d}-{d:02d} {hh:02d}:{mi:02d}"
    if time_range:
        in_time_str += f"（取时段 {time_range} 中点）"
    if is_lunar:
        in_time_str += "（农历闰月）" if leap else "（农历）"
    else:
        in_time_str += "（公历）"

    yun = ec.getYun(sex)
    start_solar = yun.getStartSolar()
    qiyun_str = f"{yun.getStartYear()}年{yun.getStartMonth()}月{yun.getStartDay()}天（首次交运 {start_solar.toYmd()}）"
    qiyun_month = start_solar.getMonth()
    dy_list = yun.getDaYun()[1:9]
    cur_year = datetime.date.today().year
    birth_solar_year = res["calc_dt"].year

    if years is None:
        y_start, y_end = cur_year - 1, cur_year + 12
    else:
        y_start, y_end = years

    ss_map = shensha(rigan, zhis[2], zhis[0], zhis)

    lines = []
    sep_eq = "=" * 68
    sep_hi = "-" * 68

    lines.append(sep_eq)
    lines.append(f"子平八字排盘报告  ·  {name}（{sex_str}）")
    lines.append(sep_eq)
    lines.append("")

    # 一、基本信息与真太阳时核查
    lines.append("【一、基本信息与真太阳时核查（硬数据）】")
    lines.append(sep_hi)
    lines.append(f"输入时间：{in_time_str}")
    lines.append(f"对应农历：{lunar.toString()}（生肖{lunar.getYearShengXiao()}）")
    lines.append(f"出生地点：{loc_str}")
    lines.append(f"换日口径：{sect_str}")
    lines.append(f"起运交运：{qiyun_str}")
    lines.append(f"胎命身宫：胎元 {ec.getTaiYuan()} / 命宫 {ec.getMingGong()} / 身宫 {ec.getShenGong()}")
    lines.append(f"日主坐支：{rigan}（{WX_GAN[rigan]}）生于{sizhu_month(zhis[1])}月 · 坐支{changsheng(rigan, zhis[2])}")
    for n in notes:
        lines.append(f"校正记录：{n}")
    if dst_warning:
        lines.append("！！夏令时告警：该日期处于中国夏令时期间（1986-1991），若按当时钟表时间记录请启用 dst=True / --dst。")
    if range_report is not None:
        if range_report["unique"]:
            c0 = range_report["candidates"][0]
            qy_span = c0["qiyun_start"] if c0["qiyun_start"] == c0["qiyun_end"] else f"{c0['qiyun_start']}~{c0['qiyun_end']}"
            lines.append(f"时段扫描：{time_range} 内四柱唯一（无跨时辰分歧），首交运 {qy_span}。")
        else:
            lines.append(f"！！时段扫描告警：{time_range} 跨越时辰边界，共 {len(range_report['candidates'])} 套候选四柱：")
            for cand in range_report["candidates"]:
                lines.append(
                    f"  - {' '.join(cand['pillars'])}  钟表 {cand['clock_start']}~{cand['clock_end']}  首交运 {cand['qiyun_start']}"
                )
    lines.append("")

    # 二、四柱排盘与五行神煞
    lines.append("【二、四柱排盘、五行统计、调候与神煞（硬数据）】")
    lines.append(sep_hi)
    col_names = ["年柱", "月柱", "日柱", "时柱"]
    for i in range(4):
        role = "日主" if i == 2 else shishen[i]
        cg_str = " / ".join(f"{g}({s})" for g, s in zip(canggan[i], ss_zhi[i]))
        lines.append(
            f"{col_names[i]}：{pillars[i]}  |  十神：{role:<4s}  |  藏干：{cg_str}"
        )
        lines.append(
            f"      纳音：{nayin[i]}  |  星运：{dishi[i]}  |  空亡：{xunkong[i]}"
        )
    lines.append(sep_hi)
    wx_line = "  ".join(f"{w}:{wx_cnt[w]}" for w in ("木", "火", "土", "金", "水"))
    missing = [w for w in ("木", "火", "土", "金", "水") if wx_cnt[w] == 0]
    miss_str = f"（缺 {'、'.join(missing)}）" if missing else "（五行俱全）"
    lines.append(f"五行本气：{wx_line}  {miss_str}")
    lines.append(f"调候提示：{tiaohou['note']}")
    if ss_map:
        ss_str = "；".join(f"{k}:{'、'.join(v)}" for k, v in ss_map.items())
    else:
        ss_str = "无常用神煞"
    lines.append(f"常用神煞：{ss_str}")
    lines.append(f"神煞备注：{SHENSHA_NOTE}")
    lines.append("")

    # 三、旺衰量化明细
    lines.append("【三、双向旺衰量化明细（启发式参考，非定论）】")
    lines.append(sep_hi)
    lines.append(f"综合得分：{total:+.1f}（参考判定：{verdict}；从格/特殊格局须另行人工定性）")
    for line in ws_detail:
        lines.append(f"  - {line}")
    lines.append("")

    # 四、完整 8 步大运
    lines.append("【四、完整 8 步大运（硬数据）】")
    lines.append(sep_hi)
    for idx, dy in enumerate(dy_list, 1):
        sy_dy = dy.getStartYear()
        ey_dy = dy.getEndYear()
        age_dy = dy.getStartAge()
        gz_dy = dy.getGanZhi()
        ss_dy = calc_shishen(rigan, gz_dy[0])
        dy_rel = analyze(pillars, None, gz_dy, quiet=True, xunkong=day_xunkong)["relations"]
        dy_rel_clean = [r.replace("流年", "大运") for r in dy_rel]
        cur_tag = " [当前大运]" if (sy_dy <= cur_year <= ey_dy) else ""
        rel_str = "；".join(dy_rel_clean) if dy_rel_clean else "无明显冲合"
        lines.append(
            f"第{idx}步  {sy_dy}.{qiyun_month:02d}-{ey_dy + 1}.{qiyun_month:02d}（{age_dy:2d}岁起）  "
            f"{gz_dy}（{ss_dy}）{cur_tag}"
        )
        lines.append(f"       信号：{rel_str}")
    lines.append("")

    # 五、流年分级信号表
    def _active_dy_for(year):
        for dy in dy_list:
            if dy.getStartYear() <= year <= dy.getEndYear():
                return dy.getGanZhi()
        return None

    lines.append(f"【五、流年作用关系（{y_start}-{y_end}，按 [极强]/[强]/[辅] 分级）】")
    lines.append(sep_hi)
    for yr in range(y_start, y_end + 1):
        n60 = (yr - 4) % 60
        ln_gz = GAN[n60 % 10] + ZHI[n60 % 12]
        act_dy = _active_dy_for(yr)
        a = analyze(pillars, act_dy, ln_gz, quiet=True, xunkong=day_xunkong)
        zhou_age = yr - birth_solar_year
        age_str = f"{zhou_age}周岁" if zhou_age >= 0 else "--"
        now_tag = " [今年]" if yr == cur_year else ""
        rel_str = "；".join(a["relations"]) if a["relations"] else "无明显冲合"
        lines.append(
            f"{yr}年（{age_str}）  大运:{act_dy or '--'}  流年:{ln_gz}（{a['shishen']}）{now_tag}"
        )
        lines.append(f"  信号：{rel_str}")
    lines.append("")

    # 六、定性推断留白槽位（软判断）
    lines.append("【六、格局、喜忌与分项推断（定性判断槽位 · 中立直出）】")
    lines.append(sep_hi)
    lines.append("1. 格局与用神定性：[待填：月令取格 / 成败救应 / 喜用与忌神 / 调候优先级]")
    lines.append("2. 过往事件校验：[待填：事后解读，按事件类型优先逐条核对]")
    lines.append("3. 性格与行为机制：[待填：收益 + 代价/风险 + 触发条件]")
    lines.append("4. 事业与财务结构：[待填：收益 + 代价/风险 + 触发条件]")
    lines.append("5. 关系、家庭与健康：[待填：收益 + 代价/风险 + 触发条件]")
    lines.append("6. 关键流年预测与反证条件：[待填：主类型 + 变化性质 + 候选排序 + 把握度 + 反证条件]")
    lines.append("")
    lines.append(sep_eq)
    lines.append("数据口径：以上第一至第五部分由本地引擎 paipan.py / liunian.py 直接计算生成。")
    lines.append(sep_eq)

    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description="子平八字纯文本排盘骨架生成器（零 Markdown）")
    p.add_argument("--date", required=True, help="出生日期 YYYY-MM-DD")
    p.add_argument("--time", default="", help="出生时间 HH:MM（与 --time-range 二选一）")
    p.add_argument("--time-range", default="", help="出生时间区间 HH:MM-HH:MM（自动扫描是否跨时辰）")
    p.add_argument("--sex", type=int, required=True, choices=[0, 1], help="性别: 1男 0女")
    p.add_argument("--lon", type=float, default=None, help="出生地东经（显式传入时覆盖 --place 查表）")
    p.add_argument("--place", default="", help="出生地名称（自动查内置经度表并展示）")
    p.add_argument("--name", default="命主", help="展示名称（支持化名）")
    p.add_argument("--years", default="", help="流年区间 START-END（默认今年前1年到后12年）")
    p.add_argument("--tz", type=float, default=8.0, help="标准时区（默认 8.0 东八区）")
    p.add_argument("--dst", action="store_true", help="是否夏令时（减 60 分钟）")
    p.add_argument("--sect", type=int, default=1, choices=[1, 2], help="1=子初换日(默认) 2=子正换日")
    p.add_argument("--lunar", action="store_true", help="输入日期为农历")
    p.add_argument("--leap", action="store_true", help="配合 --lunar 使用，表示闰月")
    p.add_argument("--out", default="", help="输出 TXT 文件路径（不填则打印到终端）")
    args = p.parse_args()

    y, mo, d = (int(x) for x in args.date.split("-"))
    hh = mi = None
    if args.time:
        hh, mi = _parse_hm(args.time)
    years = _parse_years(args.years)

    text = build_txt(
        y, mo, d, hh=hh, mi=mi,
        sex=args.sex, lon=args.lon, name=args.name, place=args.place,
        years=years, tz=args.tz, dst=args.dst, sect=args.sect,
        is_lunar=args.lunar, leap=args.leap,
        time_range=args.time_range or None,
    )
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"已生成纯文本排盘骨架: {out_path} ({len(text.encode('utf-8'))} 字节)")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
