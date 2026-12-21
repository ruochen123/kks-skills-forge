#!/usr/bin/env python3
"""公文稿自查 lint（配合 SKILL.md 第七节）。

用法:
  python3 check.py --body-file body.txt
  python3 check.py < body.txt
  python3 check.py --body "正文……" [--quiet]

自动扫第七节里可机器判定的部分：个人视角、空泛自评、过程台账数字、
时间口径混用、重复段落、同段分点序号重复、小节序号断号；
并列出分点开头与篇幅供人工核对。仅提示，不替代人工判断。
退出码 1 表示存在 ERROR/WARN，0 表示干净。
"""
import argparse
import re
import sys

# (级别, 类别, 正则, 提示)
RULES = [
    ("ERROR", "个人视角", re.compile(r"(?<!自)我(?!单位|公司|司|国|省|市|局|中心|院|校|集团|部|方|们|行)"),
     "出现“我”个人视角，改为单位主体（我单位／我公司／部门）"),
    ("ERROR", "个人视角", re.compile(r"作为[^，。；\n]{0,12}(成员|专家|检查组|专班|组员)"),
     "“作为…成员／专家组”属个人身份，改为配合／支撑表述"),
    ("WARN", "个人视角", re.compile(r"受邀|应邀"),
     "“受邀／应邀”偏个人视角，确认是否改为单位主体"),
    ("ERROR", "空泛自评", re.compile(r"成效(明显|显著|突出|斐然)"),
     "删除“成效明显／显著”式自评"),
    ("ERROR", "空泛自评", re.compile(r"(各项|各项工作|各项任务|总体)[^，。；\n]{0,8}(圆满|高效|顺利)完成"),
     "“各项…圆满完成”属自评句，删或改为具体动作"),
    ("WARN", "过程台账", re.compile(r"(全量提取|甄别|筛选|自评|备查|复核)\s*\d+\s*(项|条|项次)"),
     "疑似过程台账数字，确认能否证明成效，不能则删"),
    ("WARN", "过程台账", re.compile(r"组织\s*\d+\s*个?\s*部门[^，。；\n]{0,6}(自查|访谈)"),
     "牵头／管理动作的统计，非本单位成效则删"),
    ("INFO", "定性修饰", re.compile(r"可追溯|可核查|可管控|形成[^，。；\n]{0,6}闭环|闭环管理|全面提升|有效提升|有力(推动|保障)"),
     "定性修饰，按第五节压缩优先级可删"),
    ("INFO", "通用收尾", re.compile(r"按计划有序推进|有序推进(各项)?工作|扎实(有序|有力)?推进"),
     "“按计划有序推进”式通用收尾，删"),
    ("WARN", "动宾搭配", re.compile(r"完成[^，。；\n]{0,8}成果"),
     "“完成…成果”搭配不当，改为“形成…成果”"),
    ("WARN", "搭配", re.compile(r"按[^，。；\n]{0,20}口径组织"),
     "“按…口径组织”搭配不当，改为“对象包括…两类／按…口径分类”"),
    ("WARN", "成分残缺", re.compile(r"按[“\"][^”\"]{1,20}[”\"](?=[，。；])"),
     "“按‘…’”后疑缺“原则／要求／规定”等中心语"),
    ("WARN", "重复用词", re.compile(r"以[^。；\n]{1,30}为基础[，,][^。；\n]{0,15}基于"),
     "“以…为基础，基于…”用词重复，改为“以…为基础，依托…”"),
]

# 时间口径 token → 归属桶
PERIOD = [
    ("本周", "week"),
    ("本月", "period"), ("本季度", "period"), ("上半年", "period"), ("下半年", "period"),
    ("今年以来", "ytd"),
    ("本年度", "year"), ("全年", "year"),
]

ITEM_RE = re.compile(r"(?:^|[。；\n])[\s　]*([一二三四五六七八九十])是([^\n]{0,14})")

ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def run(raw, quiet=False):
    issues = []  # (sev, cat, line, token, msg)
    for sev, cat, pat, msg in RULES:
        for m in pat.finditer(raw):
            issues.append((sev, cat, line_of(raw, m.start()), m.group(0)[:24], msg))

    buckets = {}
    for tok, b in PERIOD:
        if tok in raw:
            buckets.setdefault(b, []).append(tok)
    if len(buckets) > 1:
        alltok = "、".join(t for toks in buckets.values() for t in toks)
        issues.append(("WARN", "时间口径", 0, alltok, "多个时间口径并存，确认全文统一（一个口径到底）"))

    # 重复段落检测
    paras = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    seen = {}
    for p in paras:
        if len(p) >= 4:
            if p in seen:
                issues.append(("WARN", "重复段落", 0, p[:18], "存在完全相同的段落，删并其一或核对意图"))
            else:
                seen[p] = True

    # 同段分点序号重复（如一段内出现两个“二是”）
    for p in paras:
        nums = re.findall(r"(?:^|[。；，,])[ \t　]*([一二三四五六七八九十])是", p)
        if len(nums) != len(set(nums)):
            dup = "、".join(sorted(set(n for n in nums if nums.count(n) > 1)))
            issues.append(("WARN", "分点序号", 0, dup + "是", "同一段内分点序号重复"))

    # 小节序号连续/重复检查（按一级标题“一、二、三、”分组）
    section_seq = []
    for p in paras:
        if re.match(r"^[一二三四五六七八九十]+、", p):
            section_seq = []
            continue
        m = re.match(r"^（([一二三四五六七八九十]+)）", p)
        if m:
            n = CN_NUM.get(m.group(1), 0)
            exp = len(section_seq) + 1
            if n != exp:
                issues.append(("WARN", "小节序号", 0, f"（{m.group(1)}）", f"小节序号不连续或重复，此处应为第{exp}项"))
            section_seq.append(n)

    issues.sort(key=lambda x: (ORDER[x[0]], x[2], x[1]))
    shown = [i for i in issues if not (quiet and i[0] == "INFO")]

    nonspace = len(re.sub(r"\s", "", raw))
    counts = {k: sum(1 for i in issues if i[0] == k) for k in ORDER}
    print(f"正文 {nonspace} 字（不含空白）｜ERROR {counts['ERROR']} WARN {counts['WARN']} INFO {counts['INFO']}")

    if shown:
        print("\n—— 自动检查 ——")
        for sev, cat, ln, tok, msg in shown:
            loc = f"L{ln}" if ln else "全局"
            print(f"[{sev}] {cat} {loc}「{tok}」：{msg}")
    else:
        print("\n自动检查：无 ERROR/WARN。")

    items = ITEM_RE.findall(raw)
    if items and not quiet:
        print("\n—— 分点开头（核对是否统一“动词+宾语”、同维度）——")
        for num, head in items:
            print(f"  {num}是{head}")

    ok = counts["ERROR"] == 0 and counts["WARN"] == 0
    return ok


def main():
    ap = argparse.ArgumentParser(description="公文稿自查 lint")
    ap.add_argument("--body", default="")
    ap.add_argument("--body-file", default="")
    ap.add_argument("--quiet", action="store_true", help="只报 ERROR/WARN，隐藏 INFO")
    a = ap.parse_args()

    if a.body_file:
        with open(a.body_file, encoding="utf-8") as f:
            raw = f.read()
    elif a.body:
        raw = a.body
    else:
        raw = sys.stdin.read()

    if not raw.strip():
        print("正文为空。")
        return 2
    return 0 if run(raw, a.quiet) else 1


if __name__ == "__main__":
    sys.exit(main())
