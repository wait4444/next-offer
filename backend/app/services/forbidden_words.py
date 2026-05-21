"""
违禁词检测服务
分三类：水分词 / 夸大词 / 敏感词
"""
import re
from typing import List, Dict

# ===== 词库定义 =====
WATERY_WORDS = [
    "负责", "参与", "协助", "配合", "参加", "完成了", "做了", "进行了",
    "负责过", "涉及", "接触", "了解到", "学习了", "参与过"
]

EXAGGERATED_WORDS = [
    "精通", "顶尖", "最强", "行业第一", "业界领先", "无与伦比", "卓越",
    "完美", "全面掌握", "深度精通", "极度熟练"
]

VAGUE_WORDS = [
    "熟悉", "了解", "接触过", "有所涉猎", "略懂", "略有了解", "有一定了解",
    "有基础", "有一些了解"
]

SENSITIVE_WORDS = [
    "政治", "宗教", "种族", "民族歧视", "性别歧视", "年龄歧视"
]

SUGGESTION_MAP = {
    # 水分词建议
    "负责": "建议改为具体动词+量化成果，如：'主导XX功能开发，将加载时间缩短30%'",
    "参与": "建议改为主动句式，如：'独立实现XX模块' 或 '主导XX方案设计'",
    "协助": "建议改为'支持/协调/推动'等更具体的动词",
    "配合": "建议改为'对接/联动/协同推进'等更专业的表述",
    # 夸大词建议
    "精通": "建议改为'熟练掌握'或'有X年实战经验'，精通门槛极高，容易面试失分",
    "顶尖": "建议用具体数据证明，如'排名前5%'或'获得XX奖项'",
    "最强": "建议改为量化描述，避免绝对化表述",
}


class ForbiddenWordDetector:
    def detect(self, text: str) -> Dict:
        results = {
            "watery": [],
            "exaggerated": [],
            "vague": [],
            "sensitive": [],
            "total_count": 0
        }

        def find_words(word_list: List[str], category: str):
            for word in word_list:
                count = text.count(word)
                if count > 0:
                    results[category].append({
                        "word": word,
                        "count": count,
                        "suggestion": SUGGESTION_MAP.get(word, f"建议减少'{word}'的使用，改为具体描述")
                    })
                    results["total_count"] += count

        find_words(WATERY_WORDS, "watery")
        find_words(EXAGGERATED_WORDS, "exaggerated")
        find_words(VAGUE_WORDS, "vague")
        find_words(SENSITIVE_WORDS, "sensitive")

        return results


forbidden_detector = ForbiddenWordDetector()
