# -*- coding: utf-8 -*-
"""流年作用关系分析器 liunian.py — 输入命局四柱+大运, 输出某年全部冲刑合害（按强弱分级）"""
# 不在模块层包装 sys.stdout (会破坏导入方)。编码交给 PYTHONIOENCODING=utf-8 或 python -X utf8

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"

TIANGAN_HE    = [('甲','己'),('乙','庚'),('丙','辛'),('丁','壬'),('戊','癸')]
TIANGAN_CHONG = [('甲','庚'),('乙','辛'),('丙','壬'),('丁','癸')]
ZHI_LIUHE     = [('子','丑'),('寅','亥'),('卯','戌'),('辰','酉'),('巳','申'),('午','未')]
ZHI_CHONG     = [('子','午'),('丑','未'),('寅','申'),('卯','酉'),('辰','戌'),('巳','亥')]
ZHI_SANHE     = [('申','子','辰'),('亥','卯','未'),('寅','午','戌'),('巳','酉','丑')]
ZHI_SANHUI    = [('寅','卯','辰'),('巳','午','未'),('申','酉','戌'),('亥','子','丑')]
ZHI_XING_3    = [('寅','巳','申'),('丑','戌','未')]
ZHI_XING_2    = [('子','卯')]
ZHI_ZIXING    = ['辰','午','酉','亥']
ZHI_HAI       = [('子','未'),('丑','午'),('寅','巳'),('卯','辰'),('申','亥'),('酉','戌')]
ZHI_PO        = [('子','酉'),('丑','辰'),('寅','亥'),('卯','午'),('巳','申'),('未','戌')]

SHENG = {'木':'火','火':'土','土':'金','金':'水','水':'木'}
KE    = {'木':'土','土':'水','水':'火','火':'金','金':'木'}

TIER_ORDER = {"极强": 0, "强": 1, "辅": 2}


def pair(a, b, tbl):
    return any((a == x and b == y) or (a == y and b == x) for x, y in tbl)


def _check_branch_xing(lz, target_z, target_label, full_sanxing_groups, items):
    """检查流年地支 lz 与单个目标地支 target_z 的相刑关系（含子卯刑、三刑全、半刑）"""
    if pair(lz, target_z, ZHI_XING_2):
        items.append(("强", f"流年{lz} 刑 {target_label}{target_z}(子卯相刑)"))
    for grp in ZHI_XING_3:
        if lz in grp and target_z in grp and lz != target_z:
            if grp in full_sanxing_groups:
                items.append(("极强", f"★流年{lz} 刑 {target_label}{target_z}({''.join(grp)}三刑全)"))
            elif not pair(lz, target_z, ZHI_CHONG):
                items.append(("辅", f"流年{lz} 刑 {target_label}{target_z}(半刑，未齐三字)"))


def calc_shishen(rigan, target_gan):
    """计算目标天干相对于日干的十神"""
    ri_idx, tg_idx = GAN.index(rigan), GAN.index(target_gan)
    dw = "木火土金水"[ri_idx // 2]
    lw = "木火土金水"[tg_idx // 2]
    same = (ri_idx % 2 == tg_idx % 2)
    if lw == dw:          return "比肩" if same else "劫财"
    if SHENG[lw] == dw:   return "偏印" if same else "正印"
    if SHENG[dw] == lw:   return "食神" if same else "伤官"
    if KE[dw] == lw:      return "偏财" if same else "正财"
    return "七杀" if same else "正官"


def analyze(natal, dayun, liunian, label="", quiet=False, xunkong=None):
    """
    natal: 四柱干支列表 [年,月,日,时]（未知柱可写 '?'）
    dayun/liunian: 干支
    xunkong: 可选，日柱空亡（如 '申酉'），传入后检测空亡填实与冲空
    """
    POS = ['年柱', '月柱', '日柱', '时柱']
    items = []  # list of (tier, text)
    lg, lz = liunian[0], liunian[1]
    dg, dz = (dayun[0], dayun[1]) if (dayun and len(dayun) >= 2 and '?' not in dayun) else (None, None)

    valid_natal_zhis = [p[1] for p in natal if p and len(p) >= 2 and '?' not in p]
    chart_zhis = valid_natal_zhis + ([dz] if dz else [])
    all_zhis = set(chart_zhis) | {lz}

    full_sanxing_groups = {
        grp for grp in ZHI_XING_3
        if lz in grp and all(b in all_zhis for b in grp)
    }

    # --- 流年 vs 大运 ---
    if dz:
        if liunian == dayun:
            items.append(("极强", f"★岁运并临（流年与大运同为 {liunian}）"))
        if pair(lg, dg, TIANGAN_CHONG) and pair(lz, dz, ZHI_CHONG):
            items.append(("极强", f"★流年{liunian} 与 大运{dayun} 天克地冲"))
        if pair(lg, dg, TIANGAN_HE):    items.append(("辅", f"流年{lg} 合 大运{dg}(天干五合)"))
        if pair(lg, dg, TIANGAN_CHONG): items.append(("辅", f"流年{lg} 冲 大运{dg}(天干相冲)"))
        if pair(lz, dz, ZHI_CHONG):     items.append(("强", f"★流年{lz} 冲 大运{dz}(六冲)"))
        if pair(lz, dz, ZHI_LIUHE):     items.append(("辅", f"流年{lz} 合 大运{dz}(六合)"))
        if pair(lz, dz, ZHI_HAI):       items.append(("辅", f"流年{lz} 害 大运{dz}(相害)"))
        if pair(lz, dz, ZHI_PO):        items.append(("辅", f"流年{lz} 破 大运{dz}(相破)"))
        if lz == dz:                    items.append(("强", f"流年{lz} 伏吟 大运{dz}"))
        if lz in ZHI_ZIXING and lz == dz:
            items.append(("强", f"流年{lz} 自刑 大运{dz}"))
        _check_branch_xing(lz, dz, "大运", full_sanxing_groups, items)

    # --- 流年 vs 命局 ---
    for i, p in enumerate(natal):
        if not p or len(p) < 2 or '?' in p:
            continue
        pg, pz = p[0], p[1]
        if pair(lg, pg, TIANGAN_CHONG) and pair(lz, pz, ZHI_CHONG):
            items.append(("极强", f"★流年{liunian} 与 {POS[i]}{p} 天克地冲"))
        if pair(lg, pg, TIANGAN_HE):    items.append(("辅", f"流年{lg} 合 {POS[i]}{pg}(五合)"))
        if pair(lg, pg, TIANGAN_CHONG): items.append(("辅", f"流年{lg} 冲 {POS[i]}{pg}(干冲)"))
        if pair(lz, pz, ZHI_CHONG):     items.append(("强", f"★流年{lz} 冲 {POS[i]}{pz}(六冲)"))
        if pair(lz, pz, ZHI_LIUHE):     items.append(("辅", f"流年{lz} 合 {POS[i]}{pz}(六合)"))
        if pair(lz, pz, ZHI_HAI):       items.append(("辅", f"流年{lz} 害 {POS[i]}{pz}(相害)"))
        if pair(lz, pz, ZHI_PO):        items.append(("辅", f"流年{lz} 破 {POS[i]}{pz}(相破)"))
        if lz == pz:                    items.append(("强", f"流年{lz} 伏吟 {POS[i]}{pz}"))
        if lz in ZHI_ZIXING and lz == pz:
            items.append(("强", f"流年{lz} 自刑 {POS[i]}"))
        _check_branch_xing(lz, pz, POS[i], full_sanxing_groups, items)

    # --- 三合/三会 成局 (流年 + 命局/大运地支) ---
    for grp, name in [(g, "三合") for g in ZHI_SANHE] + [(g, "三会") for g in ZHI_SANHUI]:
        if lz in grp:
            others = [z for z in grp if z != lz]
            if all(o in chart_zhis for o in others):
                items.append(("极强", f"★流年{lz} 与命局/大运成 {''.join(grp)}{name}局"))

    # --- 空亡填实 / 冲空（可选，按日柱空亡） ---
    if xunkong:
        if lz in xunkong:
            items.append(("强", f"流年{lz} 填实日柱空亡({xunkong})"))
        for xk in xunkong:
            if pair(lz, xk, ZHI_CHONG):
                items.append(("强", f"流年{lz} 冲空({xk}，日柱空亡{xunkong})"))

    # 按 [极强] > [强] > [辅] 排序
    items.sort(key=lambda t: TIER_ORDER[t[0]])
    out = [f"[{tier}] {txt}" for tier, txt in items]

    # --- 流年天干十神 ---
    ri = natal[2][0]
    ss = calc_shishen(ri, lg)

    if not quiet:
        print(f"\n【{label or liunian}】{liunian}  (大运 {dayun or '—'})  流年天干{lg}={ss}")
        for o in out:
            print("   " + o)
        if not out:
            print("   (与命局大运无明显冲合)")

    return dict(liunian=liunian, dayun=dayun, shishen=ss, relations=out, tiered=items)


if __name__ == "__main__":
    NATAL = ['庚午', '壬午', '戊辰', '丁巳']
    DAYUN = {
        '癸未': (1993, 2003), '甲申': (2003, 2013),
        '乙酉': (2013, 2023), '丙戌': (2023, 2033),
    }

    def get_dy(y):
        for gz, (a, b) in DAYUN.items():
            if a <= y < b:
                return gz
        return None

    def ln(y):
        n = (y - 4) % 60
        return GAN[n % 10] + ZHI[n % 12]

    print("=" * 70)
    print("  [示例盘] 流年作用关系  (庚午 壬午 戊辰 丁巳)")
    print("=" * 70)
    for y in [2024, 2025, 2026, 2027]:
        analyze(NATAL, get_dy(y), ln(y), label=f"{y}年")
