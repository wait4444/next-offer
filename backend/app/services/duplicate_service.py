"""
简历模板查重服务 - SimHash 指纹比对
"""
import re
import hashlib
from typing import List, Dict, Tuple


def _tokenize(text: str) -> List[str]:
    """改进的分词：中文采用bi-gram，英文按单词切分"""
    text = re.sub(r'\s+', ' ', text.strip())
    # 提取英文和数字
    tokens = re.findall(r'[a-zA-Z0-9]{2,}', text)
    # 提取中文字符串
    zh_strings = re.findall(r'[\u4e00-\u9fff]+', text)
    for zh in zh_strings:
        if len(zh) == 1:
            tokens.append(zh)
        else:
            for i in range(len(zh) - 1):
                tokens.append(zh[i:i+2])
    return tokens


def _simhash(text: str, bits: int = 64) -> int:
    """计算文本的 SimHash 值"""
    tokens = _tokenize(text)
    if not tokens:
        return 0

    v = [0] * bits
    for token in tokens:
        h = int(hashlib.md5(token.encode('utf-8')).hexdigest(), 16)
        for i in range(bits):
            if h & (1 << i):
                v[i] += 1
            else:
                v[i] -= 1

    fingerprint = 0
    for i in range(bits):
        if v[i] > 0:
            fingerprint |= (1 << i)
    return fingerprint


def _hamming_distance(h1: int, h2: int) -> int:
    """计算汉明距离"""
    xor = h1 ^ h2
    distance = 0
    while xor:
        distance += xor & 1
        xor >>= 1
    return distance


def _similarity(h1: int, h2: int, bits: int = 64) -> float:
    """相似度 0~1"""
    dist = _hamming_distance(h1, h2)
    return 1.0 - dist / bits


# ===== 预置简历模板指纹库 =====
# 这里用模拟数据；生产环境应从数据库加载
TEMPLATE_FINGERPRINTS: List[Dict] = [
    {
        "name": "互联网通用模板A",
        "hash": _simhash("个人信息 教育背景 工作经历 项目经历 技能特长 负责开发维护系统 参与团队协作 熟悉Java Python"),
    },
    {
        "name": "校招通用模板B",
        "hash": _simhash("基本信息 教育经历 实习经历 校园经历 技能证书 自我评价 参与负责协助配合完成工作"),
    },
    {
        "name": "应届生模板C",
        "hash": _simhash("个人简介 学历背景 项目实践 技术栈 获奖情况 在校期间担任学生会主席积极参与各类活动"),
    },
]


class DuplicateChecker:
    def check(self, resume_text: str) -> Dict:
        """
        检查简历是否与模板高度相似
        Returns:
            {
              "duplicate_rate": "25%",
              "max_similarity": 0.25,
              "matched_template": "互联网通用模板A",
              "warning_level": "low|medium|high",
              "is_risky": False
            }
        """
        resume_hash = _simhash(resume_text)
        max_sim = 0.0
        matched = None

        for template in TEMPLATE_FINGERPRINTS:
            sim = _similarity(resume_hash, template["hash"])
            if sim > max_sim:
                max_sim = sim
                matched = template["name"]

        rate_str = f"{max_sim * 100:.0f}%"

        if max_sim >= 0.85:
            level = "high"
        elif max_sim >= 0.65:
            level = "medium"
        else:
            level = "low"

        return {
            "duplicate_rate": rate_str,
            "max_similarity": round(max_sim, 3),
            "matched_template": matched if max_sim > 0.5 else None,
            "warning_level": level,
            "is_risky": max_sim >= 0.65
        }

    def is_duplicate(self, text: str, existing_hashes: List[int], threshold: float = 0.8) -> bool:
        """检查给定文本与已有的 SimHash 指纹列表是否相似度高于阈值"""
        if not existing_hashes:
            return False
        my_hash = _simhash(text)
        for h in existing_hashes:
            try:
                # 兼容存储为字符串形式的 hash
                h_int = int(h) if not isinstance(h, int) else h
                if _similarity(my_hash, h_int) >= threshold:
                    return True
            except (ValueError, TypeError):
                continue
        return False


duplicate_checker = DuplicateChecker()
