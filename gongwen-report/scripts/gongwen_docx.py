#!/usr/bin/env python3
"""公文体 Word 直出。

用法:
  python3 gongwen_docx.py --title "标题" --body-file body.txt \
      --unit "XX部门" --date "2026年11月30日" -o out.docx

body.txt: 纯文本，段落之间空一行。以 一、/（一）/1. 开头的独立短段
自动排为标题（一级黑体、二级楷体_GB2312、三级仿宋加粗），其余为正文。
"""
import argparse
import os
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

FS_TITLE = "方正小标宋简体"
FS_HEI = "黑体"
FS_KAI = "楷体_GB2312"
FS_BODY = "仿宋_GB2312"
FS_LATIN = "Times New Roman"

LEVEL1_RE = re.compile(r"^[一二三四五六七八九十]+、")
LEVEL2_RE = re.compile(r"^[（(][一二三四五六七八九十]+[）)]")
LEVEL3_RE = re.compile(r"^\d{1,2}[\.、](?!\d)")


def heading_level(text):
    """返回标题级别 1/2/3，正文返回 0。以句号收尾或过长者不判为标题。"""
    if len(text) >= 80 or text.endswith("。"):
        return 0
    if LEVEL1_RE.match(text):
        return 1
    if LEVEL2_RE.match(text):
        return 2
    if LEVEL3_RE.match(text):
        return 3
    return 0


def set_font(run, cn_font, size_pt, bold=False):
    run.font.name = FS_LATIN
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), FS_LATIN)
    rfonts.set(qn("w:hAnsi"), FS_LATIN)
    rfonts.set(qn("w:eastAsia"), cn_font)
    rfonts.set(qn("w:cs"), FS_LATIN)


def first_line_chars(par, chars=200):
    ppr = par._p.get_or_add_pPr()
    ind = ppr.find(qn("w:ind"))
    if ind is None:
        ind = ppr.makeelement(qn("w:ind"), {})
        ppr.append(ind)
    ind.set(qn("w:firstLineChars"), str(chars))
    ind.set(qn("w:firstLine"), "0")


def exact_spacing(par, pts=28.8):
    pf = par.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(pts)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)


def build(title, paragraphs, unit, date, out_path):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(3.7), Cm(3.5)
    sec.left_margin, sec.right_margin = Cm(2.8), Cm(2.6)

    if title:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(18)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(32)
        set_font(p.add_run(title), FS_TITLE, 22)

    for text in paragraphs:
        text = text.strip()
        if not text:
            continue
        p = doc.add_paragraph()
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        exact_spacing(p, 28.8)
        first_line_chars(p, 200)
        lvl = heading_level(text)
        if lvl == 1:
            font, bold = FS_HEI, False
        elif lvl == 2:
            font, bold = FS_KAI, False
        elif lvl == 3:
            font, bold = FS_BODY, True
        else:
            font, bold = FS_BODY, False
        set_font(p.add_run(text), font, 16, bold)

    if unit or date:
        for _ in range(2):
            doc.add_paragraph()
        for text in (unit, date):
            if not text:
                continue
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            exact_spacing(p, 28.8)
            p.paragraph_format.right_indent = Pt(32)
            set_font(p.add_run(text), FS_BODY, 16)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    doc.save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="")
    ap.add_argument("--body", default="", help="正文；也可用 --body-file")
    ap.add_argument("--body-file", default="")
    ap.add_argument("--unit", default="")
    ap.add_argument("--date", default="")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()

    if a.body_file:
        with open(os.path.expanduser(a.body_file), encoding="utf-8") as f:
            raw = f.read()
    else:
        raw = a.body
    paragraphs = [x for x in re.split(r"\n\s*\n", raw.strip())]
    out = build(a.title, paragraphs, a.unit, a.date, os.path.expanduser(a.out))
    print("saved:", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
