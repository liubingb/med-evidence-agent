"""04 面向对象：用 dataclass 表达一条证据记录及其审核状态。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Self


class ReviewStatus(StrEnum):
    """StrEnum 的成员既是枚举又能像字符串一样用于 JSON。"""

    PENDING = "pending"
    REVIEWED = "reviewed"
    APPROVED = "approved"


@dataclass(slots=True, kw_only=True)
class EvidenceRecord:
    """dataclass 自动生成构造方法、比较和易读的 repr。

    ``slots=True`` 减少意外增加属性；``kw_only=True`` 强制按字段名构造，
    对字段较多的数据对象更不容易传错顺序。
    """

    source_id: str
    title: str
    year: int
    tags: list[str] = field(default_factory=list)
    status: ReviewStatus = ReviewStatus.PENDING

    def __post_init__(self) -> None:
        """dataclass 初始化完成后执行最小的对象自身约束。"""

        self.title = self.title.strip()
        if not self.source_id:
            raise ValueError("source_id 不能为空")
        if not self.title:
            raise ValueError("title 不能为空")
        if self.year < 1900:
            raise ValueError("year 不合理")

    @property
    def is_recent(self) -> bool:
        """property 让计算结果像只读属性一样访问。"""

        return self.year >= 2020

    def mark_reviewed(self) -> None:
        """把状态从 pending 推进到 reviewed。"""

        if self.status is not ReviewStatus.PENDING:
            raise ValueError(f"当前状态 {self.status} 不能执行初审")
        self.status = ReviewStatus.REVIEWED

    def approve(self) -> None:
        """只有已经初审的来源才能批准。"""

        if self.status is not ReviewStatus.REVIEWED:
            raise ValueError("来源必须先 reviewed 才能 approved")
        self.status = ReviewStatus.APPROVED

    def summary(self) -> str:
        return f"{self.year} | {self.status} | {self.title}"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """类方法是一种命名构造器，适合从字典或数据库行创建对象。"""

        return cls(
            source_id=str(data["source_id"]),
            title=str(data["title"]),
            year=int(data["year"]),
            tags=list(data.get("tags", [])),
        )


@dataclass(slots=True, kw_only=True)
class TrialEvidence(EvidenceRecord):
    """继承 EvidenceRecord，并增加临床试验特有字段。"""

    registry_id: str
    participants: int = 0

    def summary(self) -> str:
        """子类可以覆盖父类方法，提供更具体的输出。"""

        # dataclass(slots=True) 会创建一个新的类对象；显式调用父类方法可以避免
        # 某些 Python 版本中零参数 super() 捕获旧类对象的问题。
        base = EvidenceRecord.summary(self)
        return f"{base} | registry={self.registry_id} | n={self.participants}"


def main() -> None:
    guideline = EvidenceRecord.from_dict(
        {
            "source_id": "who-2020-pa",
            "title": " WHO guideline on physical activity ",
            "year": 2020,
            "tags": ["exercise", "public-health"],
        }
    )
    print("创建：", guideline.summary())
    print("是否较新：", guideline.is_recent)

    guideline.mark_reviewed()
    guideline.approve()
    print("审核后：", guideline.summary())

    trial = TrialEvidence(
        source_id="trial-001",
        title="Simulated exercise trial",
        year=2025,
        registry_id="NCT-DEMO-001",
        participants=120,
    )
    print("子类：", trial.summary())


if __name__ == "__main__":
    main()
