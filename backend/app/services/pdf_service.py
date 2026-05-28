"""
PDF 简历生成服务
支持多种排版风格，参数化布局
"""
import io
import re
from typing import Dict, Optional
from loguru import logger


LAYOUT_STYLES = {
    "professional": {"primary": "#1a1a2e", "accent": "#6366f1", "font_size": 10},
    "modern": {"primary": "#2d3436", "accent": "#0984e3", "font_size": 10},
    "minimal": {"primary": "#333333", "accent": "#555555", "font_size": 11},
    "academic": {"primary": "#1a1a1a", "accent": "#8b0000", "font_size": 10},
}


def generate_resume_pdf(
    content: str,
    layout: str = "professional",
    title: str = "个人简历",
) -> bytes:
    """
    生成简历 PDF 文件。
    content: Markdown 格式的简历内容
    layout: 排版风格 (professional/modern/minimal/academic)
    返回 PDF 字节数据
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    style_cfg = LAYOUT_STYLES.get(layout, LAYOUT_STYLES["professional"])

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=2*cm, bottomMargin=2*cm,
        leftMargin=2*cm, rightMargin=2*cm
    )
    styles = getSampleStyleSheet()

    chinese_font = "Helvetica"
    fonts_to_try = [
        ("C:/Windows/Fonts/msyh.ttf", "MicrosoftYaHei"),
        ("C:/Windows/Fonts/simhei.ttf", "SimHei"),
        ("C:/Windows/Fonts/simsun.ttc", "SimSun"),
    ]
    for font_path, font_name in fonts_to_try:
        try:
            pdfmetrics.registerFont(TTFont(font_name, font_path))
            chinese_font = font_name
            break
        except Exception:
            continue

    primary = HexColor(style_cfg["primary"])
    accent = HexColor(style_cfg["accent"])
    font_size = style_cfg["font_size"]

    title_style = ParagraphStyle(
        "PDFTitle", parent=styles["Title"], fontName=chinese_font,
        fontSize=18, textColor=primary, spaceAfter=12
    )
    heading_style = ParagraphStyle(
        "PDFHeading", parent=styles["Heading2"], fontName=chinese_font,
        fontSize=13, textColor=accent, spaceBefore=14, spaceAfter=6
    )
    body_style = ParagraphStyle(
        "PDFBody", parent=styles["Normal"], fontName=chinese_font,
        fontSize=font_size, leading=16, textColor=primary
    )

    story = []
    story.append(Paragraph(title, title_style))
    story.append(HRFlowable(width="100%", thickness=1, color=accent))
    story.append(Spacer(1, 0.5*cm))

    lines = content.split("\n")
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith("## ") or line.startswith("# "):
            text = re.sub(r'^#+\s*', '', line)
            story.append(Paragraph(text, heading_style))
        elif line.startswith("- ") or line.startswith("* "):
            text = re.sub(r'^[-*]\s+', '• ', line)
            text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
            story.append(Paragraph(text, body_style))
        elif line.startswith("---"):
            story.append(HRFlowable(width="100%", thickness=0.5, color=HexColor("#ddd")))
        else:
            text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', line)
            story.append(Paragraph(text, body_style))

    story.append(Spacer(1, 1*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=HexColor("#ddd")))
    story.append(Paragraph(
        "由智能面试助手生成",
        ParagraphStyle("Footer", parent=styles["Normal"], fontName=chinese_font,
                       fontSize=8, textColor=HexColor("#999"), alignment=TA_CENTER)
    ))

    doc.build(story)
    return buf.getvalue()

