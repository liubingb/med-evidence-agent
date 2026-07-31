"""版本化、确定性的证据文本清洗、切块与本地语料读写。"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from med_evidence_agent.models import EvidenceRecord, EvidenceSource

CORPUS_SCHEMA_VERSION = "evidence-corpus-v1"
TEXT_CLEANING_VERSION = "nfkc-whitespace-v1"
CHUNKING_VERSION = "character-window-v1"
DEFAULT_MAX_CHARS = 1200
DEFAULT_OVERLAP_CHARS = 200
MAX_CORPUS_BYTES = 100 * 1024 * 1024
MAX_CORPUS_RECORDS = 100_000

_WHITESPACE_PATTERN = re.compile(r"\s+")


class EvidenceChunk(BaseModel):
    """可独立检索并追溯到一条公开证据记录的版本化文本块。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    schema_version: Literal["evidence-corpus-v1"] = CORPUS_SCHEMA_VERSION
    cleaning_version: Literal["nfkc-whitespace-v1"] = TEXT_CLEANING_VERSION
    chunking_version: Literal["character-window-v1"] = CHUNKING_VERSION
    chunk_id: str = Field(
        pattern=r"^(PMID-\d+|NCT\d{8}):c\d+:[0-9a-f]{12}$",
        description="由版本、来源、顺序和清洗后文本生成的稳定标识。",
    )
    chunk_index: int = Field(ge=0)
    source_id: str = Field(pattern=r"^(PMID-\d+|NCT\d{8})$")
    source_url: AnyHttpUrl
    source: EvidenceSource
    title: str = Field(min_length=1, max_length=2000)
    published_date: str | None = Field(default=None, min_length=4, max_length=64)
    text: str = Field(min_length=1, max_length=10_000)
    max_chars: int = Field(ge=100, le=10_000)
    overlap_chars: int = Field(ge=0, le=2_000)

    @model_validator(mode="after")
    def validate_chunk_identity(self) -> EvidenceChunk:
        """拒绝窗口参数或内容与 ``chunk_id`` 不一致的损坏语料。"""
        try:
            config = ChunkingConfig(
                max_chars=self.max_chars,
                overlap_chars=self.overlap_chars,
            )
        except ValueError as error:
            raise ValueError("chunk 窗口参数不合法") from error
        expected_chunk_id = _chunk_id(
            self.source_id,
            self.chunk_index,
            self.text,
            config,
        )
        if self.chunk_id != expected_chunk_id:
            raise ValueError("chunk_id 与版本、来源、顺序或文本不一致")
        return self


@dataclass(frozen=True, slots=True)
class ChunkingConfig:
    """确定性字符窗口的资源边界。"""

    max_chars: int = DEFAULT_MAX_CHARS
    overlap_chars: int = DEFAULT_OVERLAP_CHARS

    def __post_init__(self) -> None:
        if not 100 <= self.max_chars <= 10_000:
            raise ValueError("max_chars 必须在 100 到 10000 之间")
        if not 0 <= self.overlap_chars < self.max_chars:
            raise ValueError("overlap_chars 必须大于等于 0 且小于 max_chars")
        if self.overlap_chars > 2_000:
            raise ValueError("overlap_chars 不能超过 2000")


class CorpusFormatError(ValueError):
    """本地输入或语料文件不符合版本化合同。"""

    def __init__(self, message: str, *, line_number: int | None = None) -> None:
        super().__init__(message)
        self.line_number = line_number


def clean_evidence_text(value: str) -> str:
    """以 NFKC 和单空格规则生成跨运行一致的可索引文本。"""
    normalized = unicodedata.normalize("NFKC", value)
    without_controls = "".join(
        " " if unicodedata.category(character) in {"Cc", "Cf"} else character
        for character in normalized
    )
    return _WHITESPACE_PATTERN.sub(" ", without_controls).strip()


def chunk_evidence_record(
    record: EvidenceRecord,
    *,
    config: ChunkingConfig | None = None,
) -> list[EvidenceChunk]:
    """清洗一条证据记录并按稳定窗口生成带来源的文本块。"""
    active_config = config or ChunkingConfig()
    raw_text = record.title
    if record.abstract:
        raw_text = f"{raw_text}\n\n{record.abstract}"
    cleaned_text = clean_evidence_text(raw_text)

    chunks: list[EvidenceChunk] = []
    for chunk_index, text in enumerate(_split_text(cleaned_text, active_config)):
        chunk_id = _chunk_id(record.source_id, chunk_index, text, active_config)
        chunks.append(
            EvidenceChunk(
                chunk_id=chunk_id,
                chunk_index=chunk_index,
                source_id=record.source_id,
                source_url=record.source_url,
                source=record.source,
                title=clean_evidence_text(record.title),
                published_date=record.published_date,
                text=text,
                max_chars=active_config.max_chars,
                overlap_chars=active_config.overlap_chars,
            )
        )
    return chunks


def build_corpus(
    records: Iterable[EvidenceRecord],
    *,
    config: ChunkingConfig | None = None,
) -> list[EvidenceChunk]:
    """按 ``source_id`` 排序后构建语料，拒绝重复或过量来源。"""
    materialized = list(records)
    if len(materialized) > MAX_CORPUS_RECORDS:
        raise ValueError(f"证据记录不能超过 {MAX_CORPUS_RECORDS} 条")

    source_ids = [record.source_id for record in materialized]
    if len(source_ids) != len(set(source_ids)):
        raise ValueError("证据记录包含重复 source_id")

    chunks: list[EvidenceChunk] = []
    for record in sorted(materialized, key=lambda item: item.source_id):
        chunks.extend(chunk_evidence_record(record, config=config))
        if len(chunks) > MAX_CORPUS_RECORDS:
            raise ValueError(f"语料块不能超过 {MAX_CORPUS_RECORDS} 条")
    return chunks


def write_corpus_jsonl(path: str | Path, chunks: Iterable[EvidenceChunk]) -> None:
    """以固定键序和紧凑 JSON 原子写入可重建的 UTF-8 JSONL。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    payload_size = 0
    for chunk_number, chunk in enumerate(chunks, start=1):
        if chunk_number > MAX_CORPUS_RECORDS:
            raise ValueError(f"语料块不能超过 {MAX_CORPUS_RECORDS} 条")
        line = json.dumps(
            chunk.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        payload_size += len(line.encode("utf-8")) + 1
        if payload_size > MAX_CORPUS_BYTES:
            raise ValueError("语料输出超过 100 MiB 资源上限")
        lines.append(line)
    payload = "\n".join(lines)
    if payload:
        payload += "\n"

    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary.write(payload)
            temporary_name = temporary.name
        os.replace(temporary_name, target)
    finally:
        if temporary_name is not None:
            Path(temporary_name).unlink(missing_ok=True)


def read_corpus_jsonl(path: str | Path) -> list[EvidenceChunk]:
    """读取并验证 JSONL 版本、字段和唯一 ``chunk_id``。"""
    source = Path(path)
    if source.stat().st_size > MAX_CORPUS_BYTES:
        raise CorpusFormatError("语料文件超过 100 MiB 资源上限")

    chunks: list[EvidenceChunk] = []
    chunk_ids: set[str] = set()
    with source.open(encoding="utf-8") as corpus_file:
        for line_number, raw_line in enumerate(corpus_file, start=1):
            if not raw_line.strip():
                raise CorpusFormatError("语料文件包含空行", line_number=line_number)
            try:
                payload = json.loads(raw_line)
                chunk = EvidenceChunk.model_validate(payload)
            except (json.JSONDecodeError, ValidationError) as error:
                raise CorpusFormatError(
                    "语料行不符合版本化合同",
                    line_number=line_number,
                ) from error
            if chunk.chunk_id in chunk_ids:
                raise CorpusFormatError(
                    "语料文件包含重复 chunk_id",
                    line_number=line_number,
                )
            chunk_ids.add(chunk.chunk_id)
            chunks.append(chunk)
            if len(chunks) > MAX_CORPUS_RECORDS:
                raise CorpusFormatError(f"语料块不能超过 {MAX_CORPUS_RECORDS} 条")
    return chunks


def load_evidence_records_json(path: str | Path) -> list[EvidenceRecord]:
    """从有界 JSON 数组载入公开 ``EvidenceRecord`` 输入。"""
    source = Path(path)
    if source.stat().st_size > MAX_CORPUS_BYTES:
        raise CorpusFormatError("证据输入文件超过 100 MiB 资源上限")
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise CorpusFormatError("证据输入不是合法 JSON") from error
    if not isinstance(payload, list):
        raise CorpusFormatError("证据输入必须是 JSON 数组")
    if len(payload) > MAX_CORPUS_RECORDS:
        raise CorpusFormatError(f"证据记录不能超过 {MAX_CORPUS_RECORDS} 条")
    try:
        records = [EvidenceRecord.model_validate(item) for item in payload]
    except ValidationError as error:
        raise CorpusFormatError("证据输入不符合 EvidenceRecord 合同") from error
    if len({record.source_id for record in records}) != len(records):
        raise CorpusFormatError("证据输入包含重复 source_id")
    return records


def _split_text(text: str, config: ChunkingConfig) -> list[str]:
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        hard_end = min(start + config.max_chars, len(text))
        end = hard_end
        if hard_end < len(text):
            boundary_floor = start + config.max_chars // 2
            whitespace_boundary = text.rfind(" ", boundary_floor, hard_end + 1)
            if whitespace_boundary > start:
                end = whitespace_boundary

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break

        next_start = max(start + 1, end - config.overlap_chars)
        while (
            next_start < end
            and next_start > start
            and not text[next_start - 1].isspace()
            and not text[next_start].isspace()
        ):
            next_start += 1
        start = end if next_start >= end else next_start
    return chunks


def _chunk_id(
    source_id: str,
    chunk_index: int,
    text: str,
    config: ChunkingConfig,
) -> str:
    identity = "\x1f".join(
        (
            CORPUS_SCHEMA_VERSION,
            TEXT_CLEANING_VERSION,
            CHUNKING_VERSION,
            str(config.max_chars),
            str(config.overlap_chars),
            source_id,
            str(chunk_index),
            text,
        )
    )
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:12]
    return f"{source_id}:c{chunk_index:04d}:{digest}"
