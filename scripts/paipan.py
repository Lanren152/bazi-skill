# -*- coding: utf-8 -*-
"""
子平八字排盘引擎  paipan.py
==========================
依赖: lunar_python (已装)  —  负责 历法/节气/四柱/大运/十神/藏干/纳音/空亡/胎元命宫身宫
本文件自实现 (lunar_python 不提供或用于独立校验):
  神煞 / 十二长生显式表 / 真太阳时(含跨日、夏令时提醒、城市经度表) /
  双向旺衰量化(含克泄耗、通根打折、截脚与合绊折扣) / 调候提示 / 时段扫描
"""
import argparse, math, datetime
from lunar_python import Solar, Lunar

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
WX_GAN = {'甲':'木','乙':'木','丙':'火','丁':'火','戊':'土','己':'土','庚':'金','辛':'金','壬':'水','癸':'水'}
WX_ZHI = {'子':'水','丑':'土','寅':'木','卯':'木','辰':'土','巳':'火','午':'火',
          '未':'土','申':'金','酉':'金','戌':'土','亥':'水'}
SHENG = {'木':'火','火':'土','土':'金','金':'水','水':'木'}
KE    = {'木':'土','土':'水','水':'火','火':'金','金':'木'}
TIANGAN_HE = {('甲','己'),('己','甲'),('乙','庚'),('庚','乙'),('丙','辛'),('辛','丙'),
              ('丁','壬'),('壬','丁'),('戊','癸'),('癸','戊')}

# ---------- 1986-1991 中国夏令时精确区间 ----------
CHINA_DST_RANGES = [
    (datetime.date(1986, 5, 4),  datetime.date(1986, 9, 14)),
    (datetime.date(1987, 4, 12), datetime.date(1987, 9, 13)),
    (datetime.date(1988, 4, 10), datetime.date(1988, 9, 11)),
    (datetime.date(1989, 4, 16), datetime.date(1989, 9, 17)),
    (datetime.date(1990, 4, 15), datetime.date(1990, 9, 16)),
    (datetime.date(1991, 4, 14), datetime.date(1991, 9, 15)),
]


def is_china_dst(y, mo, d):
    """判断给定公历日期是否落入 1986-1991 中国夏令时实行区间"""
    dt = datetime.date(y, mo, d)
    return any(a <= dt <= b for a, b in CHINA_DST_RANGES)


# ---------- 内置常见城市/县经度表 (东经, 度) ----------
CITY_LON = {
    "北京": 116.40, "上海": 121.47, "天津": 117.20, "重庆": 106.55,
    "成都": 104.07, "南充": 106.11, "绵阳": 104.68, "宜宾": 104.64, "泸州": 105.44,
    "杭州": 120.15, "宁波": 121.55, "温州": 120.70, "嘉兴": 120.76, "绍兴": 120.58,
    "南京": 118.79, "苏州": 120.58, "无锡": 120.31, "徐州": 117.18, "南通": 120.89,
    "合肥": 117.23, "芜湖": 118.38, "宿州": 116.96, "砀山": 116.34, "阜阳": 115.81, "阜南": 115.59, "蚌埠": 117.39, "安庆": 117.06,
    "广州": 113.26, "深圳": 114.06, "佛山": 113.12, "东莞": 113.75, "珠海": 113.58, "汕头": 116.68,
    "武汉": 114.31, "宜昌": 111.29, "襄阳": 112.12,
    "长沙": 112.94, "株洲": 113.13, "衡阳": 112.57,
    "郑州": 113.62, "洛阳": 112.45, "开封": 114.31, "南阳": 112.53,
    "西安": 108.94, "汉中": 107.02, "勉县": 106.67, "宝鸡": 107.24, "咸阳": 108.71,
    "济南": 117.00, "青岛": 120.38, "烟台": 121.45, "临沂": 118.36, "济宁": 116.59,
    "沈阳": 123.43, "大连": 121.61, "长春": 125.32, "哈尔滨": 126.64, "抚远": 134.29,
    "福州": 119.30, "厦门": 118.09, "泉州": 118.68,
    "南昌": 115.86, "赣州": 114.93, "九江": 116.00,
    "石家庄": 114.51, "唐山": 118.18, "保定": 115.46,
    "太原": 112.55, "大同": 113.30, "呼和浩特": 111.75, "包头": 109.84,
    "昆明": 102.71, "贵阳": 106.63, "南宁": 108.37, "桂林": 110.29, "海口": 110.20, "三亚": 109.51,
    "兰州": 103.83, "西宁": 101.78, "银川": 106.23, "乌鲁木齐": 87.62, "喀什": 75.99, "拉萨": 91.11,
    "台北": 121.56, "香港": 114.17, "澳门": 113.54,
}


def lookup_lon(place):
    """按地名查内置经度表（优先匹配最长市/县名），返回 (经度, 匹配城市名) 或 (None, None)"""
    if not place:
        return None, None
    matches = [(k, v) for k, v in CITY_LON.items() if k in place]
    if not matches:
        return None, None
    # 同长度下保留更靠后的县/区级（如“成都双流”优先匹配“双流”）
    matches.sort(key=lambda kv: (len(kv[0]), place.rfind(kv[0])), reverse=True)
    name, lon = matches[0]
    return lon, name


# ---------- 十二长生: 显式表, 不推算 ----------
# 甲亥 乙午 丙寅 丁酉 戊寅 己酉 庚巳 辛子 壬申 癸卯
CS_START = {0:11, 1:6, 2:2, 3:9, 4:2, 5:9, 6:5, 7:0, 8:8, 9:3}
CS_NAME = ["长生","沐浴","冠带","临官","帝旺","衰","病","死","墓","绝","胎","养"]


def changsheng(gan, zhi):
    gi, zi = GAN.index(gan), ZHI.index(zhi)
    step = (zi - CS_START[gi]) % 12 if gi % 2 == 0 else (CS_START[gi] - zi) % 12
    return CS_NAME[step]


# ---------- 神煞表 ----------
TIANYI   = {'甲':'丑未','戊':'丑未','庚':'丑未','乙':'子申','己':'子申',
            '丙':'亥酉','丁':'亥酉','壬':'卯巳','癸':'卯巳','辛':'寅午'}
WENCHANG = {'甲':'巳','乙':'午','丙':'申','戊':'申','丁':'酉','己':'酉',
            '庚':'亥','辛':'子','壬':'寅','癸':'卯'}
YANGREN  = {'甲':'卯','乙':'寅','丙':'午','丁':'巳','戊':'午','己':'巳',
            '庚':'酉','辛':'申','壬':'子','癸':'亥'}
LUSHEN   = {'甲':'寅','乙':'卯','丙':'巳','丁':'午','戊':'巳','己':'午',
            '庚':'申','辛':'酉','壬':'亥','癸':'子'}
TAOHUA   = {'寅午戌':'卯','申子辰':'酉','巳酉丑':'午','亥卯未':'子'}
# 三合局 -> (将星=中位, 华盖=墓库, 驿马=冲头)
SANHE    = {'寅午戌':('午','戌','申'), '申子辰':('子','辰','寅'),
            '巳酉丑':('酉','丑','亥'), '亥卯未':('卯','未','巳')}
GUCHEN   = {'亥子丑':'寅','寅卯辰':'巳','巳午未':'申','申酉戌':'亥'}
GUASU    = {'亥子丑':'戌','寅卯辰':'丑','巳午未':'辰','申酉戌':'未'}
SHENSHA_NOTE = "阴干羊刃各派有分歧；神煞仅作辅助，不单断"


def _ju(z):
    for k in SANHE:
        if z in k:
            return k
    return None


def shensha(rigan, rizhi, nianzhi, sizhu_zhi):
    """天乙/文昌/羊刃/禄神 以【日干】查; 将星/华盖/驿马/桃花 以【日支或年支】查三合局; 孤辰寡宿以【年支】查"""
    out = {}

    def add(k, v):
        lst = out.setdefault(k, [])
        if v not in lst:
            lst.append(v)

    for z in sizhu_zhi:
        if z in TIANYI.get(rigan, ''): add('天乙贵人', z)
        if z == WENCHANG.get(rigan):   add('文昌', z)
        if z == YANGREN.get(rigan):    add('羊刃', z)
        if z == LUSHEN.get(rigan):     add('禄神', z)
    for base, tag in ((rizhi, '日支'), (nianzhi, '年支')):
        g = _ju(base)
        if not g:
            continue
        js, hs, ym = SANHE[g]
        if js in sizhu_zhi: add('将星', f'{js}({tag}起)')
        if hs in sizhu_zhi: add('华盖', f'{hs}({tag}起)')
        if ym in sizhu_zhi: add('驿马', f'{ym}({tag}起)')
        th = TAOHUA[g]
        if th in sizhu_zhi: add('桃花', f'{th}({tag}起)')
    for k, tbl in (('孤辰', GUCHEN), ('寡宿', GUASU)):
        for grp, v in tbl.items():
            if nianzhi in grp and v in sizhu_zhi:
                add(k, v)
    return out


# ---------- 真太阳时 ----------
def eot_minutes(doy):
    """均时差 (Equation of Time), 分钟"""
    B = math.radians(360 / 365 * (doy - 81))
    return 9.87 * math.sin(2 * B) - 7.53 * math.cos(B) - 1.5 * math.sin(B)


def to_true_solar(y, mo, d, hh, mi, lon, cst=8.0, dst=False):
    """
    钟表时 -> 真太阳时 (完整 datetime, 自动处理跨日/跨月/跨年).
    参数: cst=标准时区(默认东八区8.0), dst=是否夏令时(True则先减60分钟)
    返回: (true_dt, 经度差分钟, 均时差分钟)
    """
    base_dt = datetime.datetime(y, mo, d, hh, mi)
    if dst:
        base_dt -= datetime.timedelta(minutes=60)
    doy = base_dt.timetuple().tm_yday
    lng = (lon - cst * 15) * 4
    e = eot_minutes(doy)
    true_dt = base_dt + datetime.timedelta(minutes=round(lng + e))
    return true_dt, lng, e


# ---------- 双向旺衰量化 ----------
# 得令: 旺/相为正, 休为0(泄气不加分), 囚/死为负
WANG_XIANG = {'旺': 45, '相': 35, '休': 0, '囚': -25, '死': -45}
GEN_SCORE  = {'本气': 8, '中气': 5, '余气': 3, '无': 0}
ROOT_FACTOR = {-1: 0.30, 0: 0.50, 1: 0.75, 2: 1.00}
ROOT_NAME   = {-1: '无根虚透', 0: '余气根', 1: '中气根', 2: '本气根'}


def _state(day_wx, month_wx):
    """日主五行 vs 月令五行 -> 旺相休囚死"""
    if day_wx == month_wx:            return '旺'
    if SHENG[month_wx] == day_wx:     return '相'
    if SHENG[day_wx] == month_wx:     return '休'
    if KE[day_wx] == month_wx:        return '囚'
    return '死'


def _root_lvl(g, canggan):
    """天干某字在地支的通根等级: 2=本气 1=中气 0=余气 -1=无根(虚透)"""
    w = WX_GAN[g]
    best = -1
    for cg in canggan:
        for i, h in enumerate(cg):
            if WX_GAN[h] == w:
                best = max(best, 2 - min(i, 2))
    return best


def wangshuai_breakdown(rigan, sizhu, canggan):
    """双向旺衰量化：同时计算得令/得地/得势与克泄耗、截脚、合绊折扣，返回结构化明细字典"""
    ri_wx = WX_GAN[rigan]
    yue_wx = WX_ZHI[sizhu[1][1]]
    st = _state(ri_wx, yue_wx)
    ling = float(WANG_XIANG[st])
    detail = [f"得令: 日主{ri_wx} vs 月令{yue_wx} -> {st} ({ling:+.1f})"]

    POS_W = {'年支': 0.6, '月支': 1.0, '日支': 1.2, '时支': 0.9}
    POS_NAMES = ['年支', '月支', '日支', '时支']

    # 1) 得地: 日主在各支的根气 (帮扶项)
    di = 0.0
    for cg, pos in zip(canggan, POS_NAMES):
        best = 0
        for i, g in enumerate(cg):
            if WX_GAN[g] == ri_wx:
                lvl = '本气' if i == 0 else ('中气' if i == 1 else '余气')
                best = max(best, GEN_SCORE[lvl])
        di += best * POS_W[pos]
        if best:
            detail.append(f"得地: {pos}根气 {best} x{POS_W[pos]} = {best * POS_W[pos]:+.1f}")
    di_s = round(di * 1.6, 2)
    detail.append(f"得地小计 {di_s:+.1f}")

    # 2) 得势: 天干(除日干)比劫/印星 —— 按通根 + 截脚(坐支直接克) + 相邻合绊打折
    gans = [p[0] for p in sizhu]
    zhis = [p[1] for p in sizhu]
    shi = 0.0
    for idx, pos in ((0, '年干'), (1, '月干'), (3, '时干')):
        g = gans[idx]
        w = WX_GAN[g]
        if w == ri_wx:            base, label = 14.0, '比劫'
        elif SHENG[w] == ri_wx:   base, label = 12.0, '印星'
        else:                     continue
        lvl = _root_lvl(g, canggan)
        f = ROOT_FACTOR[lvl]
        tags = [ROOT_NAME[lvl]]
        # 截脚：坐支本气直接克该天干
        seat_wx = WX_ZHI[zhis[idx]]
        if KE[seat_wx] == w:
            f *= 0.75
            tags.append("坐支克制x0.75")
        # 合绊：与相邻天干五合
        neighbors = [gans[j] for j in (idx - 1, idx + 1) if 0 <= j < 4]
        if any((g, nb) in TIANGAN_HE for nb in neighbors):
            f *= 0.85
            tags.append("相邻合绊x0.85")
        sc = base * f
        shi += sc
        detail.append(f"得势: {pos}{g}{label} +{base:.0f}x{f:.2f}({'/'.join(tags)}) = {sc:+.1f}")
    shi = round(shi, 2)
    detail.append(f"得势小计 {shi:+.1f}")

    # 3) 克泄耗减分: 四柱地支本气 + 其他三干的官杀/食伤/财星消耗
    xie_ke = 0.0
    for z, pos in zip(zhis, POS_NAMES):
        zw = WX_ZHI[z]
        if KE[zw] == ri_wx:      pen, lbl = -6.0, '官杀克'
        elif SHENG[ri_wx] == zw: pen, lbl = -5.0, '食伤泄'
        elif KE[ri_wx] == zw:    pen, lbl = -4.0, '财星耗'
        else:                    continue
        sc = pen * POS_W[pos]
        xie_ke += sc
        detail.append(f"克泄耗: {pos}{z}({lbl}) {pen:+.0f}x{POS_W[pos]} = {sc:+.1f}")

    for idx, pos in ((0, '年干'), (1, '月干'), (3, '时干')):
        g = gans[idx]
        w = WX_GAN[g]
        if KE[w] == ri_wx:       pen, lbl = -5.0, '官杀克'
        elif SHENG[ri_wx] == w:  pen, lbl = -4.0, '食伤泄'
        elif KE[ri_wx] == w:     pen, lbl = -3.0, '财星耗'
        else:                    continue
        lvl = _root_lvl(g, canggan)
        mult = 1.0 if lvl >= 0 else 0.5
        sc = pen * mult
        xie_ke += sc
        detail.append(f"克泄耗: {pos}{g}({lbl}{'' if mult == 1.0 else ',虚透x0.5'}) = {sc:+.1f}")
    xie_ke = round(xie_ke, 2)
    detail.append(f"克泄耗小计 {xie_ke:+.1f}")

    total = round(ling + di_s + shi + xie_ke, 1)
    verdict = "偏旺" if total > 15 else ("偏弱" if total < -15 else "中和")
    return {
        "total": total,
        "verdict": verdict,
        "ling": ling,
        "di": di_s,
        "shi": shi,
        "xie_ke": xie_ke,
        "detail": detail,
    }


def wangshuai(rigan, sizhu, canggan):
    """兼容旧接口：返回 (总分, 明细列表)"""
    res = wangshuai_breakdown(rigan, sizhu, canggan)
    return res["total"], res["detail"]


# ---------- 寒暖燥湿 / 调候提示 ----------
def tiaohou_hint(rigan, month_zhi, wx_counts):
    """基于月令气候与全局火水本气计数，输出寒暖燥湿与调候优先提示"""
    fire = wx_counts.get("火", 0)
    water = wx_counts.get("水", 0)
    if month_zhi in "亥子丑":
        season = "冬季"
        climate = "寒湿偏冷"
        priority = "首喜火暖局（冬月丁火兼喜甲木引丁）"
        extra = "原局本气缺火，寒滞偏重，调候优先级高于常规扶抑。" if fire == 0 else "原局见火，仍须防大运流年水旺熄火。"
    elif month_zhi in "巳午未":
        season = "夏季"
        climate = "炎热偏燥"
        priority = "首喜水润局（尤喜癸水、壬水降温解燥）"
        extra = "原局本气缺水，燥气极重，须以水调候为先。" if water == 0 else "原局有水润泽，须防燥土克水或火局蒸干。"
    elif month_zhi in "申酉戌":
        season = "秋季"
        climate = "秋燥金旺" if (month_zhi == "戌" or fire >= 2) else "秋凉金肃"
        if fire >= 2 and water == 0:
            priority = "首喜水润燥解火，次喜金顺泄"
            extra = "秋月叠加多火且全局缺水，燥象明显，急需水润。"
        elif water == 0:
            priority = "宜水润金、兼顾寒暖平衡"
            extra = "原局缺水，气候偏干。"
        else:
            priority = "以扶抑为主，兼顾金水寒暖"
            extra = "秋月气候尚平，视全局火水强弱微调。"
    else:  # 寅卯辰
        season = "春季"
        climate = "春温微湿" if month_zhi == "辰" else "春木渐暖"
        if water >= 3 and fire == 0:
            priority = "春寒水多，喜火暖局"
            extra = "原局水多缺火，防湿寒郁木。"
        elif fire >= 3 and water == 0:
            priority = "春木见多火偏燥，宜水润泽"
            extra = "原局火旺缺水，易燥。"
        else:
            priority = "气候温和，以格局与扶抑为主"
            extra = "春月调候压力较小。"
    return {
        "season": season,
        "climate": climate,
        "priority": priority,
        "note": f"{season}({month_zhi}月)·{climate}｜调候：{priority}。{extra}",
    }


def _validate_inputs(hh, mi, sex, lon, sect, tz):
    if sex not in (0, 1):
        raise ValueError(f"sex 必须为 1(男) 或 0(女)，收到: {sex!r}")
    if sect not in (1, 2):
        raise ValueError(f"sect 必须为 1(子初换日) 或 2(子正换日)，收到: {sect!r}")
    if not (isinstance(hh, int) and 0 <= hh <= 23 and isinstance(mi, int) and 0 <= mi <= 59):
        raise ValueError(f"时间范围应为 00:00–23:59，收到: {hh}:{mi}")
    if lon is not None and not (-180 <= lon <= 180):
        raise ValueError(f"经度 lon 应在 [-180, 180] 范围内，收到: {lon!r}")
    if not (-12 <= tz <= 14):
        raise ValueError(f"时区 tz 应在 [-12, 14] 范围内，收到: {tz!r}")


# ---------- 主排盘 ----------
def paipan(y, mo, d, hh, mi, sex=1, lon=None, name="", place="",
           use_true_solar=True, sect=1, tz=8.0, dst=False, is_lunar=False, quiet=False):
    """
    sex: 1男 0女
    sect: 1=晚子时(23:00-24:00)日柱算次日(子初换日,默认)
          2=晚子时日柱算当天(子正换日)
    lon: 出生地东经；若未提供但提供了 place，自动查内置城市表
    tz: 标准时区（默认 8.0 东八区）
    dst: 是否夏令时（True 则钟表时先减 60 分钟）
    is_lunar: True 时 y, mo, d 按农历输入（闰月用负数月份，如 -4 表示闰四月）
    """
    note = []
    if lon is None and place:
        auto_lon, matched = lookup_lon(place)
        if auto_lon is not None:
            lon = auto_lon
            note.append(f"出生地「{place}」自动匹配内置经度：{matched} 东经 {lon:.2f}°")
        else:
            note.append(f"出生地「{place}」未在内置城市表中匹配到经度，未做真太阳时校正")

    _validate_inputs(hh, mi, sex, lon, sect, tz)

    if is_lunar:
        s0 = Lunar.fromYmdHms(y, mo, d, hh, mi, 0).getSolar()
        note.append(f"农历输入 {y}年{'闰' if mo < 0 else ''}{abs(mo)}月{d}日 {hh:02d}:{mi:02d}"
                    f" -> 公历 {s0.getYear()}-{s0.getMonth():02d}-{s0.getDay():02d} {hh:02d}:{mi:02d}")
        sy, smo, sd = s0.getYear(), s0.getMonth(), s0.getDay()
    else:
        sy, smo, sd = y, mo, d

    dst_warning = False
    if tz == 8.0 and is_china_dst(sy, smo, sd) and not dst:
        dst_warning = True
        note.append("!! 该日期处于中国夏令时期间(1986-1991)，若按当时钟表时间记录请加 dst=True / --dst")

    orig_dt = datetime.datetime(sy, smo, sd, hh, mi)
    base_dt = orig_dt - datetime.timedelta(minutes=60) if dst else orig_dt
    if dst:
        note.append(f"夏令时校正 -60分 -> 标准时 {base_dt.strftime('%Y-%m-%d %H:%M')}")

    calc_dt = base_dt
    if use_true_solar and lon is not None:
        calc_dt, lng, e = to_true_solar(sy, smo, sd, hh, mi, lon, cst=tz, dst=dst)
        note.append(f"经度差 {lng:+.1f}分, 均时差 {e:+.1f}分 -> 真太阳时 {calc_dt.strftime('%Y-%m-%d %H:%M')}")
        old_shichen = (base_dt.hour + 1) // 2 % 12
        new_shichen = (calc_dt.hour + 1) // 2 % 12
        if calc_dt.date() != base_dt.date():
            note.append(f"!! 真太阳时跨日: {base_dt.strftime('%Y-%m-%d %H:%M')} -> {calc_dt.strftime('%Y-%m-%d %H:%M')}, 日柱/时柱随之改变")
        elif new_shichen != old_shichen:
            note.append(f"!! 真太阳时跨时辰: {ZHI[old_shichen]}时 -> {ZHI[new_shichen]}时, 时柱随之改变")
        elif calc_dt.hour != base_dt.hour:
            note.append(f"真太阳时跨整点({base_dt.hour:02d}时 -> {calc_dt.hour:02d}时)，但仍在同一时辰({ZHI[new_shichen]}时)，时柱未变")

    s = Solar.fromYmdHms(calc_dt.year, calc_dt.month, calc_dt.day, calc_dt.hour, calc_dt.minute, 0)
    lunar = s.getLunar()
    ec = lunar.getEightChar()
    ec.setSect(sect)

    pillars = [ec.getYear(), ec.getMonth(), ec.getDay(), ec.getTime()]
    gans    = [ec.getYearGan(), ec.getMonthGan(), ec.getDayGan(), ec.getTimeGan()]
    zhis    = [ec.getYearZhi(), ec.getMonthZhi(), ec.getDayZhi(), ec.getTimeZhi()]
    canggan = [ec.getYearHideGan(), ec.getMonthHideGan(), ec.getDayHideGan(), ec.getTimeHideGan()]
    shishen = [ec.getYearShiShenGan(), ec.getMonthShiShenGan(), '日主', ec.getTimeShiShenGan()]
    ss_zhi  = [ec.getYearShiShenZhi(), ec.getMonthShiShenZhi(), ec.getDayShiShenZhi(), ec.getTimeShiShenZhi()]
    nayin   = [ec.getYearNaYin(), ec.getMonthNaYin(), ec.getDayNaYin(), ec.getTimeNaYin()]
    xunkong = [ec.getYearXunKong(), ec.getMonthXunKong(), ec.getDayXunKong(), ec.getTimeXunKong()]
    dishi   = [ec.getYearDiShi(), ec.getMonthDiShi(), ec.getDayDiShi(), ec.getTimeDiShi()]

    rigan = gans[2]
    ws = wangshuai_breakdown(rigan, pillars, canggan)
    total, detail = ws["total"], ws["detail"]

    cnt = {"木":0,"火":0,"土":0,"金":0,"水":0}
    for g in gans: cnt[WX_GAN[g]] += 1
    for z in zhis: cnt[WX_ZHI[z]] += 1
    th = tiaohou_hint(rigan, zhis[1], cnt)

    if not quiet:
        print("=" * 62)
        print(f"  四柱排盘  {name}  {'男' if sex == 1 else '女'}")
        print("=" * 62)
        print(f"  公历 {sy}-{smo:02d}-{sd:02d} {hh:02d}:{mi:02d}   农历 {lunar.toString()}")
        for n in note:
            print("  " + n)
        print(f"  生肖{lunar.getYearShengXiao()}   节气月令 {lunar.getJieQi() or '(非交节日)'}")
        print("-" * 62)
        print(f"  {'':6s}{'年柱':<8s}{'月柱':<8s}{'日柱':<8s}{'时柱':<8s}")
        print(f"  {'干支':6s}", "".join(f"{p:<8s}" for p in pillars))
        print(f"  {'天干十神':4s}", "".join(f"{ss:<8s}" for ss in shishen))
        print(f"  {'地支藏干':4s}", "".join(f"{'/'.join(c):<8s}" for c in canggan))
        print(f"  {'支中十神':4s}", "".join(f"{'/'.join(ss):<8s}" for ss in ss_zhi))
        print(f"  {'纳音':6s}", "".join(f"{p:<8s}" for p in nayin))
        print(f"  {'星运':6s}", "".join(f"{p:<8s}" for p in dishi))
        print(f"  {'空亡':6s}", "".join(f"{p:<8s}" for p in xunkong))
        print("-" * 62)
        print("  五行统计(干支本气):", "  ".join(f"{k}{v}" for k, v in cnt.items()))
        print(f"  日主 {rigan}{'（'+WX_GAN[rigan]+'）'}  "
              f"生于{sizhu_month(zhi=zhis[1])}月  十二长生: {changsheng(rigan, zhis[2])}(坐支)")
        print(f"  调候提示: {th['note']}")

        print("-" * 62)
        print("  神煞:")
        for k, v in shensha(rigan, zhis[2], zhis[0], zhis).items():
            print(f"    {k}: {'、'.join(v)}")
        print(f"  (注: {SHENSHA_NOTE})")

        print("-" * 62)
        print("  胎元/命宫/身宫:", ec.getTaiYuan(), "/", ec.getMingGong(), "/", ec.getShenGong())

        print("-" * 62)
        print(f"  旺衰双向评分 (得令/得地/得势 - 克泄耗):  总分 {total:+.1f}")
        for l in detail:
            print("    " + l)
        print(f"  => 日主{ws['verdict']}")
        if -15 <= total <= 15:
            print("     (注:『中和』= 评分居中, 须结合调候寒暖/月令冲合/通根强弱 定性复核)")

        print("-" * 62)
        yun = ec.getYun(sex)
        print(f"  起运: {yun.getStartYear()}年{yun.getStartMonth()}月{yun.getStartDay()}天 "
              f"(首次交运 {yun.getStartSolar().toYmd()})")
        dy = yun.getDaYun()
        print("  大运:")
        for i in range(1, min(9, len(dy))):
            d_ = dy[i]
            print(f"    {d_.getStartYear()}-{d_.getEndYear()}  {d_.getStartAge():>2}岁  {d_.getGanZhi()}")
        print("=" * 62)

    return dict(
        pillars=pillars, gans=gans, zhis=zhis, canggan=canggan,
        shishen=shishen, ss_zhi=ss_zhi, nayin=nayin, dishi=dishi,
        xunkong=xunkong, wx_counts=cnt, tiaohou=th,
        wangshuai_total=total, wangshuai_detail=detail, wangshuai_parts=ws,
        notes=note, dst_warning=dst_warning, lon_used=lon,
        calc_dt=calc_dt, sect=sect, ec=ec, lunar=lunar,
    )


def paipan_lunar(y, mo, d, hh, mi, leap=False, **kwargs):
    """农历排盘便捷入口: leap=True 表示闰月"""
    lunar_mo = -abs(mo) if leap else abs(mo)
    return paipan(y, lunar_mo, d, hh, mi, is_lunar=True, **kwargs)


def scan_time_range(y, mo, d, start_hm, end_hm, lon=None, place="",
                    sex=1, tz=8.0, dst=False, sect=1, step_min=5, is_lunar=False, leap=False):
    """
    扫描一个模糊出生时间段（如 '13:00' 到 '14:00'），判断是否唯一时柱或跨越时辰边界。
    返回: {'unique': bool, 'candidates': [{'pillars', 'clock_range', 'solar_range', 'qiyun_date'}]}
    """
    sh, sm = (int(x) for x in start_hm.split(":"))
    eh, em = (int(x) for x in end_hm.split(":"))
    t0 = sh * 60 + sm
    t1 = eh * 60 + em
    if t1 < t0:
        raise ValueError(f"结束时间 {end_hm} 早于开始时间 {start_hm}")
    pts = list(range(t0, t1 + 1, max(1, int(step_min))))
    if pts[-1] != t1:
        pts.append(t1)

    groups = []
    for m in pts:
        hh, mi = m // 60, m % 60
        if is_lunar:
            r = paipan_lunar(y, mo, d, hh, mi, leap=leap, sex=sex, lon=lon, place=place,
                             tz=tz, dst=dst, sect=sect, quiet=True)
        else:
            r = paipan(y, mo, d, hh, mi, sex=sex, lon=lon, place=place,
                       tz=tz, dst=dst, sect=sect, quiet=True)
        key = tuple(r["pillars"])
        clk = f"{hh:02d}:{mi:02d}"
        sol = r["calc_dt"].strftime("%Y-%m-%d %H:%M")
        qy = r["ec"].getYun(sex).getStartSolar().toYmd()
        if groups and groups[-1]["pillars"] == list(key):
            groups[-1]["clock_end"] = clk
            groups[-1]["solar_end"] = sol
            groups[-1]["qiyun_end"] = qy
        else:
            groups.append({
                "pillars": list(key),
                "clock_start": clk, "clock_end": clk,
                "solar_start": sol, "solar_end": sol,
                "qiyun_start": qy, "qiyun_end": qy,
            })

    return {"unique": len(groups) == 1, "candidates": groups}


def sizhu_month(zhi):
    return {'寅':'正','卯':'二','辰':'三','巳':'四','午':'五','未':'六',
            '申':'七','酉':'八','戌':'九','亥':'十','子':'冬','丑':'腊'}.get(zhi, zhi)


def _cli():
    p = argparse.ArgumentParser(description="子平八字排盘引擎 CLI")
    p.add_argument("--date", help="出生日期 YYYY-MM-DD")
    p.add_argument("--time", help="出生时间 HH:MM")
    p.add_argument("--time-range", help="模糊时间段扫描 HH:MM-HH:MM，如 13:00-14:00")
    p.add_argument("--sex", type=int, default=1, choices=[0, 1], help="1男 0女")
    p.add_argument("--lon", type=float, default=None, help="出生地东经")
    p.add_argument("--place", default="", help="出生地名（内置城市表自动查经度）")
    p.add_argument("--name", default="", help="展示名称")
    p.add_argument("--tz", type=float, default=8.0, help="标准时区")
    p.add_argument("--dst", action="store_true", help="夏令时(-60分)")
    p.add_argument("--sect", type=int, default=1, choices=[1, 2], help="1=子初换日 2=子正换日")
    p.add_argument("--lunar", action="store_true", help="农历输入")
    p.add_argument("--leap", action="store_true", help="农历闰月")
    args = p.parse_args()

    if not args.date:
        paipan(1990, 6, 15, 10, 30, sex=1, lon=104.07, name="[测试盘]")
        return

    y, mo, d = (int(x) for x in args.date.split("-"))
    if args.time_range:
        s_hm, e_hm = args.time_range.split("-")
        res = scan_time_range(y, mo, d, s_hm, e_hm, lon=args.lon, place=args.place,
                              sex=args.sex, tz=args.tz, dst=args.dst, sect=args.sect,
                              is_lunar=args.lunar, leap=args.leap)
        cnt = len(res["candidates"])
        status = "唯一四柱" if res["unique"] else f"跨越 {cnt} 个候选盘"
        print(f"时段扫描 {args.date} {args.time_range} -> {status}")
        for i, c in enumerate(res["candidates"], 1):
            print(f"  [{i}] {' '.join(c['pillars'])} | 钟表 {c['clock_start']}-{c['clock_end']} | "
                  f"真太阳 {c['solar_start']} ~ {c['solar_end']} | 交运 {c['qiyun_start']}")
        return

    hh, mi = (int(x) for x in (args.time or "12:00").split(":"))
    if args.lunar:
        paipan_lunar(y, mo, d, hh, mi, leap=args.leap, sex=args.sex, lon=args.lon,
                     place=args.place, name=args.name, tz=args.tz, dst=args.dst, sect=args.sect)
    else:
        paipan(y, mo, d, hh, mi, sex=args.sex, lon=args.lon, place=args.place,
               name=args.name, tz=args.tz, dst=args.dst, sect=args.sect)


if __name__ == "__main__":
    _cli()
