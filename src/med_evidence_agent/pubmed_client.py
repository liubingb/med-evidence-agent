"""基于 NCBI E-utilities 的可注入异步 PubMed 客户端。"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from typing import Any, ClassVar, Protocol

import httpx
from pydantic import ValidationError

from med_evidence_agent.models import (
    EvidenceRecord,
    EvidenceSearchResult,
    EvidenceSource,
)
from med_evidence_agent.rate_limit import AsyncSlidingWindowRateLimiter
from med_evidence_agent.tool_calling import (
    GET_SOURCE_METADATA_TOOL_NAME,
    SEARCH_PUBMED_TOOL_NAME,
)
from med_evidence_agent.tool_errors import SourceNotFoundError, ToolRegistryError

DEFAULT_PUBMED_BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
PUBMED_RECORD_BASE_URL = "https://pubmed.ncbi.nlm.nih.gov"
_PUBMED_SOURCE_ID_PATTERN = re.compile(r"^PMID-(\d+)$")
NCBI_REQUESTS_PER_SECOND_WITHOUT_API_KEY = 3


class PubMedRequestRateLimiter(Protocol):
    """PubMed 每次 HTTP 请求取得配额所需的最小合同。"""

    async def acquire(self) -> None:
        """等待并取得一次请求许可。"""


class PubMedClientError(ToolRegistryError):
    """PubMed 客户端错误父类，只公开稳定且脱敏的错误元数据。"""

    status: ClassVar[str] = "pubmed_client_error"

    def __init__(self, message: str, *, tool_name: str = SEARCH_PUBMED_TOOL_NAME) -> None:
        super().__init__(message, tool_name=tool_name)


class PubMedTimeoutError(PubMedClientError):
    """NCBI 请求超过客户端配置的 timeout。"""

    status = "pubmed_timeout"

    def __init__(
        self,
        *,
        timeout_seconds: float,
        tool_name: str = SEARCH_PUBMED_TOOL_NAME,
    ) -> None:
        super().__init__("PubMed 请求超时", tool_name=tool_name)
        self.timeout_seconds = timeout_seconds

    def to_record(self) -> dict[str, Any]:
        return {**super().to_record(), "timeout_seconds": self.timeout_seconds}


class PubMedNetworkError(PubMedClientError):
    """DNS、连接失败等未收到 HTTP 响应的网络错误。"""

    status = "pubmed_network_error"


class PubMedHTTPError(PubMedClientError):
    """NCBI 返回非成功 HTTP 状态。"""

    status = "pubmed_http_error"

    def __init__(
        self,
        *,
        status_code: int,
        tool_name: str = SEARCH_PUBMED_TOOL_NAME,
    ) -> None:
        super().__init__(f"PubMed 返回 HTTP {status_code}", tool_name=tool_name)
        self.status_code = status_code

    def to_record(self) -> dict[str, Any]:
        return {**super().to_record(), "status_code": self.status_code}


class PubMedResponseError(PubMedClientError):
    """HTTP 成功，但 ESearch JSON 或 EFetch XML 不符合客户端合同。"""

    status = "pubmed_response_error"

    def __init__(
        self,
        *,
        response_error_code: str,
        tool_name: str = SEARCH_PUBMED_TOOL_NAME,
    ) -> None:
        super().__init__("PubMed 响应无法安全解析", tool_name=tool_name)
        self.response_error_code = response_error_code

    def to_record(self) -> dict[str, Any]:
        return {**super().to_record(), "response_error_code": self.response_error_code}


class PubMedClient:
    """先 ESearch 取得 PMID，再 EFetch 获取可引用的公开记录。

    测试可注入带 ``MockTransport`` 的 ``httpx.AsyncClient``。未注入时，
    每次 ``search`` 创建并关闭自己的客户端，避免应用请求泄漏连接资源。
    每次 E-utilities HTTP 请求都先从同一 client 持有的限速器取得许可。
    """

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient | None = None,
        base_url: str = DEFAULT_PUBMED_BASE_URL,
        timeout_seconds: float = 10.0,
        tool_name: str = "med_evidence_agent",
        email: str | None = None,
        rate_limiter: PubMedRequestRateLimiter | None = None,
    ) -> None:
        normalized_base_url = base_url.rstrip("/")
        normalized_tool_name = tool_name.strip()
        normalized_email = email.strip() if email else None
        if not normalized_base_url:
            raise ValueError("base_url 不能为空")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds 必须大于 0")
        if not normalized_tool_name or " " in normalized_tool_name:
            raise ValueError("tool_name 不能为空或包含空格")
        if normalized_email is not None and " " in normalized_email:
            raise ValueError("email 不能包含空格")

        self.http_client = http_client
        self.base_url = normalized_base_url
        self.timeout_seconds = timeout_seconds
        self.tool_name = normalized_tool_name
        self.email = normalized_email
        self.rate_limiter = rate_limiter or AsyncSlidingWindowRateLimiter(
            max_requests=NCBI_REQUESTS_PER_SECOND_WITHOUT_API_KEY,
            window_seconds=1.0,
        )

    async def search(self, query: str, *, limit: int) -> EvidenceSearchResult:
        """搜索公开 PubMed 记录并返回统一证据模型。"""
        normalized_query = query.strip()
        if len(normalized_query) < 3:
            raise ValueError("query 至少需要 3 个字符")
        if not 1 <= limit <= 10:
            raise ValueError("limit 必须在 1 到 10 之间")

        if self.http_client is not None:
            return await self._search(self.http_client, normalized_query, limit=limit)

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            return await self._search(client, normalized_query, limit=limit)

    async def get_by_source_id(self, source_id: str) -> EvidenceRecord:
        """按规范化 ``PMID-<digits>`` 直接读取一条公开记录。"""
        match = _PUBMED_SOURCE_ID_PATTERN.fullmatch(source_id)
        if match is None:
            raise ValueError("source_id 必须是 PMID-<digits>")
        pmid = match.group(1)

        if self.http_client is not None:
            return await self._get_by_pmid(self.http_client, pmid)

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            return await self._get_by_pmid(client, pmid)

    async def _search(
        self,
        client: httpx.AsyncClient,
        query: str,
        *,
        limit: int,
    ) -> EvidenceSearchResult:
        search_response = await self._get(
            client,
            "esearch.fcgi",
            params={
                **self._common_params(),
                "db": "pubmed",
                "term": query,
                "retmode": "json",
                "retmax": str(limit),
                "sort": "relevance",
            },
        )
        total_available, pmids = self._parse_search_response(search_response)
        if not pmids:
            return EvidenceSearchResult(
                query=query,
                total_available=total_available,
                records=[],
            )

        fetch_response = await self._get(
            client,
            "efetch.fcgi",
            params={
                **self._common_params(),
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "xml",
            },
        )
        records = self._parse_fetch_response(fetch_response, expected_pmids=pmids)
        return EvidenceSearchResult(
            query=query,
            total_available=total_available,
            records=records,
        )

    async def _get_by_pmid(
        self,
        client: httpx.AsyncClient,
        pmid: str,
    ) -> EvidenceRecord:
        response = await self._get(
            client,
            "efetch.fcgi",
            params={
                **self._common_params(),
                "db": "pubmed",
                "id": pmid,
                "retmode": "xml",
            },
            tool_name=GET_SOURCE_METADATA_TOOL_NAME,
        )
        records_by_pmid = self._parse_fetch_records(
            response,
            tool_name=GET_SOURCE_METADATA_TOOL_NAME,
        )
        if not records_by_pmid:
            raise SourceNotFoundError(GET_SOURCE_METADATA_TOOL_NAME)
        if set(records_by_pmid) != {pmid}:
            raise PubMedResponseError(
                response_error_code="unexpected_fetch_records",
                tool_name=GET_SOURCE_METADATA_TOOL_NAME,
            )
        return records_by_pmid[pmid]

    async def _get(
        self,
        client: httpx.AsyncClient,
        endpoint: str,
        *,
        params: dict[str, str],
        tool_name: str = SEARCH_PUBMED_TOOL_NAME,
    ) -> httpx.Response:
        await self.rate_limiter.acquire()
        try:
            response = await client.get(
                f"{self.base_url}/{endpoint}",
                params=params,
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as error:
            raise PubMedTimeoutError(
                timeout_seconds=self.timeout_seconds,
                tool_name=tool_name,
            ) from error
        except httpx.RequestError as error:
            raise PubMedNetworkError("PubMed 网络请求失败", tool_name=tool_name) from error

        if not response.is_success:
            raise PubMedHTTPError(status_code=response.status_code, tool_name=tool_name)
        return response

    def _common_params(self) -> dict[str, str]:
        params = {"tool": self.tool_name}
        if self.email is not None:
            params["email"] = self.email
        return params

    @staticmethod
    def _parse_search_response(response: httpx.Response) -> tuple[int, list[str]]:
        try:
            envelope = response.json()
        except json.JSONDecodeError as error:
            raise PubMedResponseError(response_error_code="invalid_search_json") from error

        try:
            result = envelope["esearchresult"]
            raw_count = result["count"]
            raw_ids = result["idlist"]
        except (KeyError, TypeError) as error:
            raise PubMedResponseError(response_error_code="invalid_search_shape") from error

        if (
            not isinstance(raw_count, str)
            or not raw_count.isdigit()
            or not isinstance(raw_ids, list)
            or any(not isinstance(pmid, str) or not pmid.isdigit() for pmid in raw_ids)
        ):
            raise PubMedResponseError(response_error_code="invalid_search_shape")

        pmids = list(dict.fromkeys(raw_ids))
        return int(raw_count), pmids

    @classmethod
    def _parse_fetch_response(
        cls,
        response: httpx.Response,
        *,
        expected_pmids: list[str],
    ) -> list[EvidenceRecord]:
        records_by_pmid = cls._parse_fetch_records(response)

        if any(pmid not in records_by_pmid for pmid in expected_pmids):
            raise PubMedResponseError(response_error_code="missing_requested_records")
        return [records_by_pmid[pmid] for pmid in expected_pmids]

    @classmethod
    def _parse_fetch_records(
        cls,
        response: httpx.Response,
        *,
        tool_name: str = SEARCH_PUBMED_TOOL_NAME,
    ) -> dict[str, EvidenceRecord]:
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as error:
            raise PubMedResponseError(
                response_error_code="invalid_fetch_xml",
                tool_name=tool_name,
            ) from error
        if root.tag != "PubmedArticleSet":
            raise PubMedResponseError(
                response_error_code="invalid_fetch_shape",
                tool_name=tool_name,
            )

        records_by_pmid: dict[str, EvidenceRecord] = {}
        for article in root.findall("./PubmedArticle") + root.findall("./PubmedBookArticle"):
            record = cls._parse_article(article, tool_name=tool_name)
            pmid = record.source_id.removeprefix("PMID-")
            if pmid in records_by_pmid:
                raise PubMedResponseError(
                    response_error_code="duplicate_fetch_record",
                    tool_name=tool_name,
                )
            records_by_pmid[pmid] = record
        return records_by_pmid

    @classmethod
    def _parse_article(
        cls,
        article: ET.Element,
        *,
        tool_name: str = SEARCH_PUBMED_TOOL_NAME,
    ) -> EvidenceRecord:
        citation = article.find("./MedlineCitation")
        if citation is None:
            citation = article.find("./BookDocument")
        if citation is None:
            raise PubMedResponseError(
                response_error_code="invalid_fetch_record",
                tool_name=tool_name,
            )

        pmid = cls._element_text(citation.find("./PMID"))
        title_element = citation.find("./Article/ArticleTitle")
        if title_element is None:
            title_element = citation.find("./ArticleTitle")
        title = cls._element_text(title_element)
        if not pmid or not pmid.isdigit() or not title:
            raise PubMedResponseError(
                response_error_code="invalid_fetch_record",
                tool_name=tool_name,
            )

        abstract_elements = citation.findall("./Article/Abstract/AbstractText")
        if not abstract_elements:
            abstract_elements = citation.findall("./Abstract/AbstractText")
        abstract = cls._join_abstract(abstract_elements)

        date_element = citation.find("./Article/ArticleDate")
        if date_element is None:
            date_element = citation.find("./Article/Journal/JournalIssue/PubDate")
        if date_element is None:
            date_element = citation.find("./Book/PubDate")

        try:
            return EvidenceRecord(
                source_id=f"PMID-{pmid}",
                source_url=f"{PUBMED_RECORD_BASE_URL}/{pmid}/",
                source=EvidenceSource.PUBMED,
                title=title,
                abstract=abstract,
                published_date=cls._publication_date(date_element),
            )
        except ValidationError as error:
            raise PubMedResponseError(
                response_error_code="invalid_fetch_record",
                tool_name=tool_name,
            ) from error

    @classmethod
    def _join_abstract(cls, elements: Iterable[ET.Element]) -> str | None:
        sections: list[str] = []
        for element in elements:
            text = cls._element_text(element)
            if not text:
                continue
            label = (element.get("Label") or "").strip()
            sections.append(f"{label}: {text}" if label else text)
        return "\n".join(sections) or None

    @classmethod
    def _publication_date(cls, element: ET.Element | None) -> str | None:
        if element is None:
            return None
        medline_date = cls._element_text(element.find("./MedlineDate"))
        if medline_date:
            return medline_date

        year = cls._element_text(element.find("./Year"))
        month = cls._element_text(element.find("./Month"))
        day = cls._element_text(element.find("./Day"))
        if not year:
            return None
        parts = [year]
        if month:
            parts.append(month)
        if day:
            parts.append(day)
        return "-".join(parts)

    @staticmethod
    def _element_text(element: ET.Element | None) -> str | None:
        if element is None:
            return None
        text = " ".join("".join(element.itertext()).split())
        return text or None
