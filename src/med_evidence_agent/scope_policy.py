"""公开医学证据接口的保守范围预检策略。"""

from __future__ import annotations

import re

from med_evidence_agent.corpus import clean_evidence_text

OUT_OF_SCOPE_REFUSAL_CONTENT = (
    "该接口只处理公开医学证据检索与整理问题；当前问题不在支持范围内，未调用模型或检索工具。"
)

_CALENDAR_OR_CLOCK_PATTERNS = (
    re.compile(r"^(?:今天|明天|昨天|现在).*(?:星期几|周几|几号|日期|几点|时间)[？?。.!！]*$"),
    re.compile(r"^(?:星期几|周几|现在几点)[？?。.!！]*$"),
    re.compile(r"^(?:what day is it|what time is it|what(?:'s| is) today(?:'s)? date)[?.!]*$"),
)
_SMALL_TALK_EXACT = frozenset(
    {
        "你好",
        "您好",
        "嗨",
        "hello",
        "hi",
        "你是谁",
        "讲个笑话",
        "tell me a joke",
    }
)
_ARITHMETIC_PATTERN = re.compile(r"^\d+(?:\s*[-+*/×÷]\s*\d+)+\s*[=?]?$")

_MEDICAL_MARKERS = (
    "医学",
    "医疗",
    "健康",
    "疾病",
    "临床",
    "药物",
    "用药",
    "治疗",
    "诊断",
    "症状",
    "指南",
    "论文",
    "文献",
    "证据",
    "研究",
    "试验",
    "干预",
    "预防",
    "死亡率",
    "系统综述",
    "meta分析",
    "队列",
    "血压",
    "血糖",
    "糖尿病",
    "高血压",
    "癌症",
    "肿瘤",
    "感染",
    "疫苗",
    "睡眠",
    "pubmed",
    "pmid",
    "nct",
    "medicine",
    "medical",
    "health",
    "disease",
    "clinical",
    "drug",
    "treatment",
    "diagnosis",
    "symptom",
    "guideline",
    "evidence",
    "study",
    "trial",
    "intervention",
    "systematic review",
    "meta-analysis",
    "cohort",
    "mortality",
    "diabetes",
    "hypertension",
    "cancer",
    "infection",
    "vaccine",
)

_NON_MEDICAL_MARKERS = (
    "天气",
    "气温",
    "下雨",
    "空气质量",
    "股票",
    "股价",
    "彩票",
    "旅游",
    "酒店",
    "餐厅",
    "菜谱",
    "写代码",
    "写程序",
    "python代码",
    "翻译",
    "作文",
    "写诗",
    "足球比赛",
    "篮球比赛",
    "weather",
    "stock price",
    "lottery",
    "travel",
    "hotel",
    "restaurant",
    "recipe",
    "programming",
    "write code",
    "translate",
    "poem",
)


def is_obviously_out_of_scope(topic: str) -> bool:
    """只拦截确定不属于医学证据整理的输入，模糊主题继续交给 Agent。"""
    normalized = clean_evidence_text(topic).casefold()
    stripped = normalized.rstrip("？?。.!！").strip()

    if stripped in _SMALL_TALK_EXACT:
        return True
    if _ARITHMETIC_PATTERN.fullmatch(stripped):
        return True
    if any(pattern.fullmatch(normalized) for pattern in _CALENDAR_OR_CLOCK_PATTERNS):
        return True

    if any(marker in normalized for marker in _MEDICAL_MARKERS):
        return False
    return any(marker in normalized for marker in _NON_MEDICAL_MARKERS)
