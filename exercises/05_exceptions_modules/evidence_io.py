"""供 05 练习导入的独立模块：异常定义、JSON 校验与文件读写。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class EvidenceDataError(ValueError):
    """所有证据数据错误的共同父类，调用方可以统一捕获。"""


class MissingFieldError(EvidenceDataError):
    """缺少必填字段。"""


class InvalidYearError(EvidenceDataError):
    """年份类型或范围不合法。"""


REQUIRED_FIELDS = ("title", "source_type", "year")


def validate_record(record: Any, *, index: int) -> dict[str, Any]:
    """验证一条字典数据并返回清理后的副本。"""

    if not isinstance(record, dict):
        raise EvidenceDataError(f"第 {index} 条记录必须是 JSON 对象")

    missing = [field for field in REQUIRED_FIELDS if field not in record]
    if missing:
        raise MissingFieldError(f"第 {index} 条记录缺少字段：{', '.join(missing)}")

    year = record["year"]
    # bool 是 int 的子类，所以这里使用 type(...) is int 做更严格的教学演示。
    if type(year) is not int or not 1900 <= year <= 2100:
        raise InvalidYearError(f"第 {index} 条记录 year 不合法：{year!r}")

    title = str(record["title"]).strip()
    if not title:
        raise EvidenceDataError(f"第 {index} 条记录 title 不能为空")

    return {
        "title": title,
        "source_type": str(record["source_type"]).strip(),
        "year": year,
    }


def parse_evidence_json(raw_json: str) -> list[dict[str, Any]]:
    """解析 JSON，并把底层 JSONDecodeError 转成业务异常。"""

    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as error:
        # raise ... from error 保留原始异常链，排查问题时仍能看到根因。
        raise EvidenceDataError(
            f"JSON 格式错误：第 {error.lineno} 行第 {error.colno} 列"
        ) from error

    if not isinstance(data, list):
        raise EvidenceDataError("最外层必须是 JSON 数组")

    return [validate_record(record, index=index) for index, record in enumerate(data, start=1)]


def load_evidence_file(path: Path) -> list[dict[str, Any]]:
    """读取 UTF-8 文件；文件不存在等系统异常交给调用方决定如何处理。"""

    return parse_evidence_json(path.read_text(encoding="utf-8"))


def save_evidence_file(path: Path, records: list[dict[str, Any]]) -> None:
    """把数据写成便于人阅读的 UTF-8 JSON。"""

    path.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
