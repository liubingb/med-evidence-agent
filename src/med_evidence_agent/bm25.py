"""不依赖外部服务的确定性 BM25 检索基线。"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable

from pydantic import BaseModel, ConfigDict, Field

from med_evidence_agent.corpus import EvidenceChunk, clean_evidence_text

BM25_TOKENIZER_VERSION = "unicode-alphanumeric-v1"
MAX_INDEX_CHUNKS = 100_000
MAX_QUERY_CHARS = 1_000
MAX_SEARCH_LIMIT = 100

_TOKEN_PATTERN = re.compile(r"[^\W_]+", flags=re.UNICODE)


class BM25SearchHit(BaseModel):
    """带稳定排名、分数和完整来源 chunk 的一次命中。"""

    model_config = ConfigDict(extra="forbid")

    rank: int = Field(ge=1)
    score: float = Field(gt=0)
    chunk: EvidenceChunk


def tokenize_for_bm25(text: str) -> list[str]:
    """使用固定 Unicode 字母数字规则切词并统一大小写。"""
    normalized = clean_evidence_text(text).casefold()
    return _TOKEN_PATTERN.findall(normalized)


class BM25Index:
    """在小规模内存语料上实现 Okapi BM25。"""

    def __init__(
        self,
        chunks: Iterable[EvidenceChunk],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        if k1 <= 0:
            raise ValueError("k1 必须大于 0")
        if not 0 <= b <= 1:
            raise ValueError("b 必须在 0 到 1 之间")

        self.chunks = list(chunks)
        if len(self.chunks) > MAX_INDEX_CHUNKS:
            raise ValueError(f"BM25 索引不能超过 {MAX_INDEX_CHUNKS} 个 chunk")
        if len({chunk.chunk_id for chunk in self.chunks}) != len(self.chunks):
            raise ValueError("BM25 索引包含重复 chunk_id")

        self.k1 = k1
        self.b = b
        self._term_frequencies = [Counter(tokenize_for_bm25(chunk.text)) for chunk in self.chunks]
        self._document_lengths = [
            sum(term_frequency.values()) for term_frequency in self._term_frequencies
        ]
        self._average_document_length = (
            sum(self._document_lengths) / len(self._document_lengths)
            if self._document_lengths
            else 0.0
        )
        self._document_frequencies: Counter[str] = Counter()
        for term_frequency in self._term_frequencies:
            self._document_frequencies.update(term_frequency.keys())

    def search(self, query: str, *, limit: int = 5) -> list[BM25SearchHit]:
        """返回分数大于 0 的命中，并用 ``chunk_id`` 稳定处理同分。"""
        if len(query) > MAX_QUERY_CHARS:
            raise ValueError(f"query 不能超过 {MAX_QUERY_CHARS} 个字符")
        query_tokens = tokenize_for_bm25(query)
        if not query_tokens:
            raise ValueError("query 必须至少包含一个字母或数字")
        if not 1 <= limit <= MAX_SEARCH_LIMIT:
            raise ValueError(f"limit 必须在 1 到 {MAX_SEARCH_LIMIT} 之间")
        if not self.chunks:
            return []

        scores: list[tuple[float, EvidenceChunk]] = []
        for chunk, term_frequency, document_length in zip(
            self.chunks,
            self._term_frequencies,
            self._document_lengths,
            strict=True,
        ):
            score = self._score_document(query_tokens, term_frequency, document_length)
            if score > 0:
                scores.append((score, chunk))

        scores.sort(key=lambda item: (-item[0], item[1].chunk_id))
        return [
            BM25SearchHit(rank=rank, score=score, chunk=chunk)
            for rank, (score, chunk) in enumerate(scores[:limit], start=1)
        ]

    def _score_document(
        self,
        query_tokens: list[str],
        term_frequency: Counter[str],
        document_length: int,
    ) -> float:
        score = 0.0
        document_count = len(self.chunks)
        average_length = self._average_document_length or 1.0
        for term in set(query_tokens):
            frequency = term_frequency.get(term, 0)
            if frequency == 0:
                continue
            document_frequency = self._document_frequencies[term]
            inverse_document_frequency = math.log(
                1 + (document_count - document_frequency + 0.5) / (document_frequency + 0.5)
            )
            denominator = frequency + self.k1 * (
                1 - self.b + self.b * document_length / average_length
            )
            score += inverse_document_frequency * (frequency * (self.k1 + 1) / denominator)
        return score
