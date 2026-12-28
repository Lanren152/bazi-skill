# -*- coding: utf-8 -*-
"""
子平八字技能 — 自检闸门  selftest.py
====================================
运行:  python -X utf8 selftest.py
退出码: 0 = 全部通过, 1 = 有失败

【为什么要这个文件】
排盘是可验证的事实计算。这个技能的核心资产不是"提示词写得好"，
是算法经过了独立对拍。任何改动之后必须跑这个文件，红了就不许用。

覆盖:
  1. 日柱算法 vs lunar_python 批量对拍 (1900-2100)
  2. 节气时刻 vs 天文台公布值 + 节气交界前后换柱
  3. 大运顺逆 (阳男顺/阳年女逆/阴男逆/阴年女顺)
  4. 十二长生 与 禄神表/羊刃表 交叉自洽
  5. 神煞 抽查、去重与流派备注
  6. 真太阳时（含跨零点跨日、夏令时、1986-1991 自动告警、时区、内置城市经度表）
  7. 子时换日流派 (sect=1 vs sect=2) 与 scan_time_range 时段跨时辰扫描
  8. paipan() 主流程、入参校验、农历闰月排盘
  9. 双向旺衰量化（通根虚透、坐支克制、相邻合绊、克泄耗扣分）
 10. 调候提示 tiaohou_hint()
 11. liunian.py 十神全量、地支相刑、岁运并临、天克地冲、空亡填实/冲空、信号分级排序
 12. render_html.build_html() 离线看板完整性与零外链检验
 13. render_txt.build_txt() 零 Markdown 纯文本骨架完整性检验
"""
import sys, random, datetime
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from lunar_python import Solar
from paipan import (
    GAN, ZHI, SHENSHA_NOTE,
    changsheng, shensha, to_true_solar, is_china_dst, lookup_lon,
    LUSHEN, YANGREN, wangshuai, wangshuai_breakdown, tiaohou_hint,
    paipan, paipan_lunar, scan_time_range,
)
from liunian import analyze, calc_shishen
from render_html import build_html
from render_txt import build_txt

FAIL = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAIL.append(name)


# ── 1. 日柱算法 vs lunar_python ──────────────────────────────────
print("\n[1] 日柱算法对拍 (独立实现 vs lunar_python, 1900-2100)")


def jdn(y, m, d):
    a = (14 - m) // 12
    yy = y + 4800 - a
    mm = m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045


def my_day(y, m, d):
    n = (jdn(y, m, d) + 49) % 60
    return GAN[n % 10] + ZHI[n % 12]


random.seed(42)
d0 = datetime.date(1900, 1, 1)
span = (datetime.date(2100, 12, 31) - d0).days
bad = 0
for _ in range(3000):
    dt = d0 + datetime.timedelta(days=random.randrange(span))
    if my_day(dt.year, dt.month, dt.day) != \
       Solar.fromYmdHms(dt.year, dt.month, dt.day, 12, 0, 0).getLunar().getEightChar().getDay():
        bad += 1
check("3000个随机日期日柱一致", bad == 0, f"不一致 {bad} 个")
check("2000-01-01 日柱 = 戊午",
      Solar.fromYmdHms(2000, 1, 1, 12, 0, 0).getLunar().getEightChar().getDay() == "戊午")


# ── 2. 节气 vs 官方公布值 + 交界前后换柱 ─────────────────────────
print("\n[2] 节气时刻 vs 天文台公布值 (2026) + 交界换柱")
jt = Solar.fromYmdHms(2026, 6, 1, 12, 0, 0).getLunar().getJieQiTable()
OFFICIAL = {
    "立春": "2026-02-04 04:02", "惊蛰": "2026-03-05 21:59",
    "清明": "2026-04-05 02:40", "立夏": "2026-05-05 19:48",
}
for k, exp in OFFICIAL.items():
    got = jt[k].toYmdHms()[:16]
    g = datetime.datetime.strptime(got, "%Y-%m-%d %H:%M")
    e = datetime.datetime.strptime(exp, "%Y-%m-%d %H:%M")
    check(f"{k} {got} ≈ {exp} (≤60秒)", abs((g - e).total_seconds()) <= 60)

before_lc = paipan(2026, 2, 4, 4, 0, sex=1, use_true_solar=False, quiet=True)
after_lc  = paipan(2026, 2, 4, 4, 4, sex=1, use_true_solar=False, quiet=True)
check("立春前 2026-02-04 04:00 -> 乙巳年 己丑月",
      before_lc["pillars"][0] == "乙巳" and before_lc["pillars"][1] == "己丑",
      f"实得 {before_lc['pillars'][:2]}")
check("立春后 2026-02-04 04:04 -> 丙午年 庚寅月",
      after_lc["pillars"][0] == "丙午" and after_lc["pillars"][1] == "庚寅",
      f"实得 {after_lc['pillars'][:2]}")


# ── 3. 大运顺逆 ──────────────────────────────────────────────────
print("\n[3] 大运顺逆 (阳男阴女顺排 / 阴男阳女逆排)")
CASES = [
    (1990, 6, 15, 10, 30, 1, "阳", "顺"),
    (1990, 6, 15, 10, 30, 0, "阳", "逆"),
    (1991, 6, 15, 10, 30, 1, "阴", "逆"),
    (1991, 6, 15, 10, 30, 0, "阴", "顺"),
]
for y, mo, d, h, mi, sex, yy, exp in CASES:
    ec = Solar.fromYmdHms(y, mo, d, h, mi, 0).getLunar().getEightChar()
    dy = ec.getYun(sex).getDaYun()
    mz = ec.getMonthZhi()
    nz = dy[1].getGanZhi()[1]
    step = (ZHI.index(nz) - ZHI.index(mz)) % 12
    got = "顺" if step == 1 else ("逆" if step == 11 else f"?({step})")
    check(f"{yy}年{'男' if sex == 1 else '女'} -> {exp}排", got == exp, f"实际{got}")


# ── 4. 十二长生 自洽 ─────────────────────────────────────────────
print("\n[4] 十二长生 与 禄神/羊刃表 交叉自洽")
mism = 0
for g in GAN:
    lh = [ZHI[z] for z in range(12) if changsheng(g, ZHI[z]) == "临官"][0]
    dw = [ZHI[z] for z in range(12) if changsheng(g, ZHI[z]) == "帝旺"][0]
    if lh != LUSHEN[g] or dw != YANGREN[g]:
        mism += 1
check("临官位==禄位 且 帝旺位==羊刃位 (十干)", mism == 0, f"不一致 {mism}")
check("乙长生在午(阴干非寄阳干)", changsheng("乙", "午") == "长生")
check("辛长生在子", changsheng("辛", "子") == "长生")


# ── 5. 神煞 抽查、去重与流派备注 ─────────────────────────────────
print("\n[5] 神煞抽查、去重与流派备注")
s = shensha("庚", "申", "戌", ["戌", "子", "申", "酉"])
check("庚日主 -> 羊刃酉", s.get("羊刃") == ["酉"])
check("庚日主 -> 禄神申", s.get("禄神") == ["申"])
check("庚日主 -> 文昌亥(酉戌申无亥,应为空)", "文昌" not in s)
s2 = shensha("辛", "亥", "午", ["午", "午", "亥", "巳"])
check("辛日支亥(亥卯未) -> 驿马巳", any("巳" in x for x in s2.get("驿马", [])))
s3 = shensha("庚", "申", "申", ["申", "申", "申", "申"])
check("四柱同支不重复输出禄神", s3.get("禄神") == ["申"], f"实得 {s3.get('禄神')}")
check("SHENSHA_NOTE 包含阴干羊刃流派分歧说明", "阴干羊刃" in SHENSHA_NOTE and "不单断" in SHENSHA_NOTE)


# ── 6. 真太阳时、1986-1991 夏令时告警、城市经度表 ────────────────
print("\n[6] 真太阳时（含跨日、夏令时、1986-1991 告警、时区、城市经度表）")
dt1, lng1, e1 = to_true_solar(2000, 11, 12, 15, 30, 116.40)
check("北京 11月中旬 经度差与均时差几乎抵消",
      dt1 == datetime.datetime(2000, 11, 12, 15, 31) and abs(lng1 + 14.4) < 0.2 and abs(e1 - 15.4) < 0.6,
      f"实得 {dt1}, lng={lng1:+.1f}, eot={e1:+.1f}")

dt2, _, _ = to_true_solar(1990, 6, 15, 12, 0, 87.6)
check("乌鲁木齐 6月 12:00 -> 09:50 左右", dt2.hour == 9 and dt2.date() == datetime.date(1990, 6, 15), f"实得 {dt2}")

dt_west, _, _ = to_true_solar(1990, 6, 15, 0, 30, 87.6)
check("乌鲁木齐 00:30 -> 跨回前一日 22:20 左右",
      dt_west.date() == datetime.date(1990, 6, 14) and dt_west.hour == 22, f"实得 {dt_west}")
res_west = paipan(1990, 6, 15, 0, 30, sex=1, lon=87.6, quiet=True)
res_prev = paipan(1990, 6, 14, 22, 20, sex=1, use_true_solar=False, quiet=True)
check("paipan 跨回前一日后日柱与前一日一致",
      res_west["pillars"][2] == res_prev["pillars"][2],
      f"跨日得 {res_west['pillars'][2]} vs 期望 {res_prev['pillars'][2]}")

dt_east, _, _ = to_true_solar(1990, 6, 15, 23, 40, 134.0)
check("抚远 134°E 23:40 -> 跨进次日 00:36 左右",
      dt_east.date() == datetime.date(1990, 6, 16) and dt_east.hour == 0, f"实得 {dt_east}")

dt_dst, _, _ = to_true_solar(1990, 6, 15, 12, 0, 120.0, cst=8.0, dst=True)
check("夏令时 dst=True 扣减 60 分钟", dt_dst.hour == 11, f"实得 {dt_dst}")
dt_tokyo, lng_tk, _ = to_true_solar(1990, 6, 15, 12, 0, 139.69, cst=9.0)
check("东京 tz=9.0 经度差约+18.8分", abs(lng_tk - 18.76) < 0.2 and dt_tokyo.hour == 12, f"实得 {dt_tokyo}")

# 1986-1991 中国夏令时窗口告警
check("1990-06-15 命中中国夏令时窗口", is_china_dst(1990, 6, 15) is True)
check("1992-06-15 不命中中国夏令时窗口", is_china_dst(1992, 6, 15) is False)
p_dst_warn = paipan(1990, 6, 15, 10, 0, sex=1, place="北京", dst=False, quiet=True)
p_dst_ok   = paipan(1990, 6, 15, 10, 0, sex=1, place="北京", dst=True, quiet=True)
check("夏令时窗口内 dst=False 触发 dst_warning=True", p_dst_warn["dst_warning"] is True)
check("夏令时窗口内 dst=True 不触发告警", p_dst_ok["dst_warning"] is False)

# 内置城市经度查表
check("lookup_lon('北京市') -> (116.4, '北京')", lookup_lon("北京市") == (116.4, "北京"), f"实得 {lookup_lon('北京市')}")
check("lookup_lon('上海市') -> (121.47, '上海')", lookup_lon("上海市") == (121.47, "上海"), f"实得 {lookup_lon('上海市')}")
check("paipan(place='成都') 自动填入经度", abs(paipan(1995, 5, 10, 10, 0, sex=1, place="成都", quiet=True)["lon_used"] - 104.07) < 0.05)


# ── 7. 子时换日流派 + 时段跨时辰扫描 ─────────────────────────────
print("\n[7] 子时换日流派 (sect=1 vs sect=2) + scan_time_range()")
day_cur  = paipan(2024, 6, 15, 12, 0, sex=1, use_true_solar=False, quiet=True)["pillars"][2]
day_next = paipan(2024, 6, 16, 12, 0, sex=1, use_true_solar=False, quiet=True)["pillars"][2]
p_s1 = paipan(2024, 6, 15, 23, 30, sex=1, use_true_solar=False, sect=1, quiet=True)
p_s2 = paipan(2024, 6, 15, 23, 30, sex=1, use_true_solar=False, sect=2, quiet=True)
p_def = paipan(2024, 6, 15, 23, 30, sex=1, use_true_solar=False, quiet=True)
check("23:30 sect=1 (子初换日) -> 次日日柱", p_s1["pillars"][2] == day_next, f"{p_s1['pillars'][2]} vs {day_next}")
check("23:30 sect=2 (子正换日) -> 当天日柱", p_s2["pillars"][2] == day_cur, f"{p_s2['pillars'][2]} vs {day_cur}")
check("paipan 默认 sect=1 (子初换日)", p_def["sect"] == 1 and p_def["pillars"][2] == day_next)

scan_uniq = scan_time_range(1995, 8, 12, "13:10", "14:10", sex=0, place="上海")
scan_split = scan_time_range(1995, 8, 12, "12:40", "13:20", sex=0, place="上海")
check("scan_time_range 13:10-14:10 上海 -> 四柱唯一", scan_uniq["unique"] is True and len(scan_uniq["candidates"]) == 1)
check("scan_time_range 12:40-13:20 上海 -> 检出跨午/未时 2 套候选盘",
      scan_split["unique"] is False and len(scan_split["candidates"]) == 2,
      f"实得 {len(scan_split['candidates'])} 套")


# ── 8. paipan() 主流程、入参校验、农历闰月 ───────────────────────
print("\n[8] paipan() 主流程、入参校验、农历闰月")
p_leap = paipan_lunar(2020, 4, 15, 10, 0, leap=True, sex=1, use_true_solar=False, quiet=True)
p_sol  = paipan(2020, 6, 6, 10, 0, sex=1, use_true_solar=False, quiet=True)
check("农历闰月排盘 (2020闰四月十五 == 公历2020-06-06)",
      p_leap["pillars"] == p_sol["pillars"], f"{p_leap['pillars']} vs {p_sol['pillars']}")

def _raises_value_error(fn):
    try:
        fn()
        return False
    except ValueError:
        return True

check("非法 sex='男' 抛出 ValueError", _raises_value_error(lambda: paipan(1990, 6, 15, 10, 0, sex="男", quiet=True)))
check("非法小时 hh=25 抛出 ValueError", _raises_value_error(lambda: paipan(1990, 6, 15, 25, 0, sex=1, quiet=True)))
check("非法经度 lon=200 抛出 ValueError", _raises_value_error(lambda: paipan(1990, 6, 15, 10, 0, sex=1, lon=200, quiet=True)))
check("非法 sect=3 抛出 ValueError", _raises_value_error(lambda: paipan(1990, 6, 15, 10, 0, sex=1, sect=3, quiet=True)))


# ── 9. 双向旺衰量化 ──────────────────────────────────────────────
print("\n[9] 双向旺衰量化（虚透打折、坐支克制、相邻合绊、克泄耗扣分）")
# 虚构盘A：甲木生未月，乙酉 癸未 甲午 己巳 -> 癸无根虚透、乙坐酉受克、火土泄耗重 -> 明确偏弱 (< -15)
cg_a = [['辛'], ['己', '丁', '乙'], ['丁', '己'], ['丙', '戊', '庚']]
bd_a = wangshuai_breakdown("甲", ["乙酉", "癸未", "甲午", "己巳"], cg_a)
check("虚构盘A(甲木未月虚透+克泄耗重) -> 明确偏弱 (<-15) 且检出无根虚透与坐支克制",
      bd_a["total"] < -15 and any("无根虚透" in d for d in bd_a["detail"]) and any("坐支克制" in d for d in bd_a["detail"]),
      f"实得 {bd_a['total']:+.1f}")

# 虚构盘B：乙木生巳月，甲申 己巳 乙未 癸未 -> 巳火泄、双未耗、申金克、甲己合绊 -> 不再虚高偏旺 (<= 15)
cg_b = [['庚', '壬', '戊'], ['丙', '戊', '庚'], ['己', '丁', '乙'], ['己', '丁', '乙']]
bd_b = wangshuai_breakdown("乙", ["甲申", "己巳", "乙未", "癸未"], cg_b)
check("虚构盘B(乙木巳月克泄耗+合绊) -> 不再虚高偏旺 (total <= 15)",
      bd_b["total"] <= 15 and bd_b["xie_ke"] < 0 and any("相邻合绊" in d for d in bd_b["detail"]),
      f"实得 {bd_b['total']:+.1f}, xie_ke={bd_b['xie_ke']:+.1f}")

# 虚构盘C：甲木生寅月，甲寅 丙寅 甲寅 壬申 -> 明显偏旺 (> +15)
cg_c = [['甲', '丙', '戊'], ['甲', '丙', '戊'], ['甲', '丙', '戊'], ['庚', '壬', '戊']]
tot_c, _ = wangshuai("甲", ["甲寅", "丙寅", "甲寅", "壬申"], cg_c)
check("虚构盘C(甲木寅月三重本气禄根) -> 明确偏旺 (> +15)", tot_c > 15, f"实得 {tot_c:+.1f}")


# ── 10. 调候提示 tiaohou_hint() ──────────────────────────────────
print("\n[10] 调候提示 tiaohou_hint()")
th_winter = tiaohou_hint("丁", "子", {"木": 1, "火": 1, "土": 1, "金": 1, "水": 4})
th_summer = tiaohou_hint("乙", "午", {"木": 2, "火": 3, "土": 3, "金": 0, "水": 0})
th_spring = tiaohou_hint("甲", "卯", {"木": 3, "火": 1, "土": 1, "金": 1, "水": 2})
check("冬月(子月)寒湿 -> 调候首喜火暖局", th_winter["season"] == "冬季" and "寒" in th_winter["climate"] and "火" in th_winter["priority"], th_winter["note"])
check("夏月(午月)炎燥缺水 -> 调候首喜水润局", th_summer["season"] == "夏季" and "燥" in th_summer["climate"] and "水" in th_summer["priority"], th_summer["note"])
check("春月(卯月)气候温和 -> 调候压力较小", th_spring["season"] == "春季" and "温和" in th_spring["priority"], th_spring["note"])


# ── 11. liunian.py 十神、相刑、岁运并临、天克地冲、空亡、分级 ─────
print("\n[11] liunian.py 十神全量 + 相刑 + 岁运并临 + 天克地冲 + 空亡 + 分级")
EXP_WU = {
    '甲': '七杀', '乙': '正官', '丙': '偏印', '丁': '正印', '戊': '比肩',
    '己': '劫财', '庚': '食神', '辛': '伤官', '壬': '偏财', '癸': '正财',
}
bad_wu = [(g, calc_shishen('戊', g), exp) for g, exp in EXP_WU.items() if calc_shishen('戊', g) != exp]
check("阳干(戊土) 对十干十神全对 (10/10)", not bad_wu, f"错误: {bad_wu}")

EXP_GUI = {
    '甲': '伤官', '乙': '食神', '丙': '正财', '丁': '偏财', '戊': '正官',
    '己': '七杀', '庚': '正印', '辛': '偏印', '壬': '劫财', '癸': '比肩',
}
bad_gui = [(g, calc_shishen('癸', g), exp) for g, exp in EXP_GUI.items() if calc_shishen('癸', g) != exp]
check("阴干(癸水) 对十干十神全对 (10/10)", not bad_gui, f"错误: {bad_gui}")

# 纯虚构测试盘 ['己丑', '丙寅', '戊午', '庚申']
r_dw = analyze(['己丑', '丙寅', '戊午', '庚申'], '戊申', '丁未', quiet=True)
check("analyze() 戊日遇丁未 -> 正印", r_dw["shishen"] == "正印", f"实得 {r_dw['shishen']}")
check("丑未两字(无戌)不误报三刑", not any("三刑" in x for x in r_dw["relations"]), f"关系: {r_dw['relations']}")

r_3x = analyze(['己丑', '丙寅', '戊午', '庚申'], '丁未', '庚戌', quiet=True)
check("丑+大运未+流年戌 -> 报丑戌未三刑全",
      any("丑戌未三刑全" in x for x in r_3x["relations"]), f"关系: {r_3x['relations']}")

r_2x = analyze(['己丑', '丙寅', '戊午', '庚申'], '戊申', '庚戌', quiet=True)
check("丑+流年戌(无未) -> 报半刑（未齐三字）",
      any("半刑，未齐三字" in x for x in r_2x["relations"]), f"关系: {r_2x['relations']}")

r_zm = analyze(['甲子', '丙寅', '戊午', '庚申'], '戊申', '乙卯', quiet=True)
check("子卯相刑检出", any("子卯相刑" in x for x in r_zm["relations"]), f"关系: {r_zm['relations']}")

# 岁运并临 + 伏吟 + 自刑 + 未知时辰 '?' + 排序验证 ([极强] 在最前)
r_sybl = analyze(['甲子', '丙寅', '戊申', '?'], '丙午', '丙午', quiet=True)
check("岁运并临 + 伏吟 + 自刑检出（且 [极强] 排在首位）",
      any("岁运并临" in x for x in r_sybl["relations"])
      and any("伏吟 大运午" in x for x in r_sybl["relations"])
      and any("自刑 大运午" in x for x in r_sybl["relations"])
      and r_sybl["relations"][0].startswith("[极强]"),
      f"首条: {r_sybl['relations'][0] if r_sybl['relations'] else '空'}")

# 天克地冲（流年庚申 vs 原局甲寅：甲庚相冲 + 寅申六冲）
r_tkdc = analyze(['甲寅', '丙午', '戊戌', '壬子'], '丁未', '庚申', quiet=True)
check("天克地冲检出且定级为 [极强]",
      any("[极强]" in x and "天克地冲" in x for x in r_tkdc["relations"]),
      f"关系: {r_tkdc['relations']}")

# 空亡填实与冲空（日柱空亡 '申酉'：遇酉为填实，遇卯为冲空）
r_xk_fill  = analyze(['甲子', '丙寅', '戊午', '庚辰'], '丁未', '辛酉', quiet=True, xunkong='申酉')
r_xk_clash = analyze(['甲子', '丙寅', '戊午', '庚辰'], '丁未', '乙卯', quiet=True, xunkong='申酉')
check("空亡填实检出 (申酉空遇酉)", any("填实日柱空亡" in x for x in r_xk_fill["relations"]), f"关系: {r_xk_fill['relations']}")
check("冲空检出 (申酉空遇卯冲酉)", any("冲空" in x for x in r_xk_clash["relations"]), f"关系: {r_xk_clash['relations']}")


# ── 12. render_html.build_html() ─────────────────────────────────
print("\n[12] render_html.build_html() 离线看板与完整报告检验")
html_doc = build_html(1990, 6, 15, 10, 30, sex=1, place="北京", name="测试男命", years=(2025, 2027), dst=False)
check("HTML 不含任何外部 http/https 链接", "http://" not in html_doc and "https://" not in html_doc)
check("HTML 包含三张核心表 + 调候 + 夏令时告警 + 分级徽章 + 无障碍工具栏",
      all(tok in html_doc for tok in ("表一 · 四柱排盘", "表二 · 大运总览", "表三 · 流年速览", "调候提示", "夏令时告警", "阴干羊刃", "一键复制纯文本")))

sample_analysis = {
    "summary": {"headline": "测试总论", "strength": "中和偏弱", "pattern": "偏财格", "favorable": ["火"], "unfavorable": ["水"], "points": ["要点一"]},
    "dimensions": [{"title": "性格与天赋", "basis": "食伤生财", "plain": "大白话测试", "gain": "上手快", "risk": "易急躁", "trigger": "金水旺年"}],
    "validations": [{"year": "2025", "pillar": "戊申 / 乙巳", "signal": "天克地冲", "event_type": "职业", "actual": "测试事件", "accuracy": "类型命中", "note": "事后核对"}],
    "forecasts": [{"year": "2027 丁未", "title": "推进年", "level": "绿灯推进", "main_type": "婚恋", "nature": "合配偶宫", "candidates": "结婚 > 搬迁", "confidence": "高", "falsification": "无动作则失准", "checklist": ["留足现金流"]}],
    "relations": [{"person": "伴侣测试", "pillars": "戊寅 庚申 癸丑 ?", "synergy": ["戊癸合"], "friction": ["丑午害"], "advice": "明确分工"}],
    "remedies": [{"category": "日常补益", "items": ["多晒太阳"]}],
}
full_html = build_html(1990, 6, 15, 10, 30, sex=1, place="北京", name="测试男命", years=(2025, 2027), dst=False, analysis=sample_analysis)
check("完整报告 HTML 零外链且包含4标签页 ARIA、六大软判断板块与勾选清单",
      ("http://" not in full_html and "https://" not in full_html)
      and all(tok in full_html for tok in ("子平八字完整报告", 'role="tablist"', "定性总览", "分项推演", "历史事件校验对账", "未来可证伪预测与防护清单", "合盘与家人对照", "日常补益与趋避落地", 'type="checkbox"')))


# ── 13. render_txt.build_txt() ───────────────────────────────────
print("\n[13] render_txt.build_txt() 零 Markdown 纯文本骨架检验")
txt_doc = build_txt(1995, 8, 12, sex=0, place="上海", name="测试女命", years=(2025, 2027), time_range="13:10-14:10")
has_md_header = any(line.lstrip().startswith("#") for line in txt_doc.splitlines())
check("TXT 无 Markdown 标题符号 (#) 且无反引号 (`)", (not has_md_header) and ("`" not in txt_doc))
check("TXT 包含六大纯文本区块 + 调候 + 时段扫描",
      all(tok in txt_doc for tok in ("【一、基本信息与真太阳时核查（硬数据）】", "【二、四柱排盘", "【三、双向旺衰量化明细", "【四、完整 8 步大运", "【五、流年作用关系", "【六、格局、喜忌与分项推断", "调候提示", "时段扫描")))


# ── 汇总 ─────────────────────────────────────────────────────────
print("\n" + "=" * 56)
if FAIL:
    print(f"  FAILED: {len(FAIL)} 项")
    for f in FAIL:
        print(f"    - {f}")
    print("=" * 56)
    sys.exit(1)
print("  全部通过 ✓  引擎可用")
print("=" * 56)
sys.exit(0)
