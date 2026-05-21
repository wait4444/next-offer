"""
简历解析服务
支持：PDF / DOCX / DOC
"""
import io
import re
from pathlib import Path
from typing import Optional
from loguru import logger


class ResumeParser:
    """简历文本提取器"""

    def parse(self, file_data: bytes, filename: str) -> dict:
        """
        解析简历文件，返回结构化文本信息
        Returns:
            {
                "raw_text": str,           # 完整原始文本
                "sections": dict,          # 分段文本
                "contact_info": dict,      # 联系方式
                "parse_success": bool,
                "error": str | None
            }
        """
        ext = Path(filename).suffix.lower()
        try:
            if ext == ".pdf":
                raw_text = self._parse_pdf(file_data)
            elif ext in (".docx", ".doc"):
                raw_text = self._parse_docx(file_data)
            else:
                return {"parse_success": False, "error": f"不支持的文件格式: {ext}"}

            sections = self._split_sections(raw_text)
            contact_info = self._extract_contact(raw_text)

            return {
                "raw_text": raw_text,
                "sections": sections,
                "contact_info": contact_info,
                "parse_success": True,
                "error": None,
            }
        except Exception as e:
            logger.error(f"简历解析失败: {e}")
            return {"parse_success": False, "error": str(e), "raw_text": ""}

    def _parse_pdf(self, file_data: bytes) -> str:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(io.BytesIO(file_data)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        return "\n".join(text_parts)

    def _parse_docx(self, file_data: bytes) -> str:
        from docx import Document
        doc = Document(io.BytesIO(file_data))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n".join(paragraphs)

    def _split_sections(self, text: str) -> dict:
        """按常见简历章节分割"""
        section_keywords = {
            "basic_info": ["基本信息", "个人信息", "personal information"],
            "education": ["教育背景", "教育经历", "education"],
            "work_experience": ["工作经历", "工作经验", "实习经历", "work experience"],
            "projects": ["项目经历", "项目经验", "project experience"],
            "skills": ["技能", "专业技能", "skills", "技术栈"],
            "awards": ["获奖", "荣誉", "awards"],
            "self_intro": ["自我评价", "个人简介", "about me"],
        }
        sections = {}
        lines = text.split("\n")
        current_section = "other"
        current_lines = []

        for line in lines:
            line_lower = line.lower().strip()
            matched = False
            for section, keywords in section_keywords.items():
                if any(kw in line_lower for kw in keywords):
                    if current_lines:
                        sections[current_section] = "\n".join(current_lines)
                    current_section = section
                    current_lines = []
                    matched = True
                    break
            if not matched:
                current_lines.append(line)

        if current_lines:
            sections[current_section] = "\n".join(current_lines)

        return sections

    def _extract_contact(self, text: str) -> dict:
        """提取联系方式"""
        phone_pattern = r"1[3-9]\d{9}"
        email_pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
        wechat_pattern = r"微信[：:]\s*(\S+)"
        github_pattern = r"github\.com/(\S+)"
        linkedin_pattern = r"linkedin\.com/in/(\S+)"

        phones = re.findall(phone_pattern, text)
        emails = re.findall(email_pattern, text)
        wechat = re.findall(wechat_pattern, text)
        github = re.findall(github_pattern, text, re.IGNORECASE)
        linkedin = re.findall(linkedin_pattern, text, re.IGNORECASE)

        return {
            "phone": phones[0] if phones else None,
            "email": emails[0] if emails else None,
            "wechat": wechat[0] if wechat else None,
            "github": github[0] if github else None,
            "linkedin": linkedin[0] if linkedin else None,
        }


resume_parser = ResumeParser()
