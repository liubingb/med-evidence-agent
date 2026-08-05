"""ClinicalTrials.gov API v2 的可注入异步公开试验客户端。"""

from __future__ import annotations

import json
import re
from typing import Any, ClassVar

import httpx
from pydantic import ValidationError

from med_evidence_agent.models import (
    EvidenceRecord,
    EvidenceSearchResult,
    EvidenceSource,
)
from med_evidence_agent.tool_calling import SEARCH_TRIALS_TOOL_NAME, TrialStatus
from med_evidence_agent.tool_errors import ToolRegistryError

DEFAULT_CLINICAL_TRIALS_BASE_URL = "https://clinicaltrials.gov/api/v2"
CLINICAL_TRIALS_RECORD_BASE_URL = "https://clinicaltrials.gov/study"
_NCT_ID_PATTERN = re.compile(r"^NCT\d{8}$")
_STATUS_FILTERS: dict[TrialStatus, str] = {
    TrialStatus.RECRUITING: "RECRUITING",
    TrialStatus.ACTIVE: "ACTIVE_NOT_RECRUITING",
    TrialStatus.COMPLETED: "COMPLETED",
}


class ClinicalTrialsClientError(ToolRegistryError):
    """ClinicalTrials.gov 客户端错误父类，只公开稳定脱敏元数据。"""

    status: ClassVar[str] = "clinical_trials_client_error"

    def __init__(self, message: str) -> None:
        super().__init__(message, tool_name=SEARCH_TRIALS_TOOL_NAME)


class ClinicalTrialsTimeoutError(ClinicalTrialsClientError):
    """ClinicalTrials.gov 请求超过客户端 timeout。"""

    status = "clinical_trials_timeout"

    def __init__(self, *, timeout_seconds: float) -> None:
        super().__init__("ClinicalTrials.gov 请求超时")
        self.timeout_seconds = timeout_seconds

    def to_record(self) -> dict[str, Any]:
        return {**super().to_record(), "timeout_seconds": self.timeout_seconds}


class ClinicalTrialsNetworkError(ClinicalTrialsClientError):
    """未收到 HTTP 响应的网络错误。"""

    status = "clinical_trials_network_error"


class ClinicalTrialsHTTPError(ClinicalTrialsClientError):
    """ClinicalTrials.gov 返回非成功 HTTP 状态。"""

    status = "clinical_trials_http_error"

    def __init__(self, *, status_code: int) -> None:
        super().__init__(f"ClinicalTrials.gov 返回 HTTP {status_code}")
        self.status_code = status_code

    def to_record(self) -> dict[str, Any]:
        return {**super().to_record(), "status_code": self.status_code}


class ClinicalTrialsResponseError(ClinicalTrialsClientError):
    """HTTP 成功，但 API v2 JSON 不符合客户端合同。"""

    status = "clinical_trials_response_error"

    def __init__(self, *, response_error_code: str) -> None:
        super().__init__("ClinicalTrials.gov 响应无法安全解析")
        self.response_error_code = response_error_code

    def to_record(self) -> dict[str, Any]:
        return {**super().to_record(), "response_error_code": self.response_error_code}


class ClinicalTrialsClient:
    """搜索 API v2 公开登记记录并映射到统一证据合同。"""

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient | None = None,
        base_url: str = DEFAULT_CLINICAL_TRIALS_BASE_URL,
        timeout_seconds: float = 10.0,
    ) -> None:
        normalized_base_url = base_url.rstrip("/")
        if not normalized_base_url:
            raise ValueError("base_url 不能为空")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds 必须大于 0")

        self.http_client = http_client
        self.base_url = normalized_base_url
        self.timeout_seconds = timeout_seconds

    async def search(
        self,
        condition: str,
        *,
        status: TrialStatus,
        limit: int,
    ) -> EvidenceSearchResult:
        """按公开主题与可选登记状态搜索临床试验。"""
        normalized_condition = condition.strip()
        if len(normalized_condition) < 3:
            raise ValueError("condition 至少需要 3 个字符")
        if not 1 <= limit <= 10:
            raise ValueError("limit 必须在 1 到 10 之间")

        if self.http_client is not None:
            return await self._search(
                self.http_client,
                normalized_condition,
                status=status,
                limit=limit,
            )

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            return await self._search(
                client,
                normalized_condition,
                status=status,
                limit=limit,
            )

    async def _search(
        self,
        client: httpx.AsyncClient,
        condition: str,
        *,
        status: TrialStatus,
        limit: int,
    ) -> EvidenceSearchResult:
        params = {
            "query.term": condition,
            "pageSize": str(limit),
            "countTotal": "true",
            "format": "json",
            "fields": ",".join(
                (
                    "NCTId",
                    "BriefTitle",
                    "OfficialTitle",
                    "BriefSummary",
                    "StudyFirstPostDate",
                )
            ),
        }
        if status is not TrialStatus.ALL:
            params["filter.overallStatus"] = _STATUS_FILTERS[status]

        response = await self._get(client, params=params)
        total_available, records = self._parse_search_response(response)
        return EvidenceSearchResult(
            query=condition,
            total_available=total_available,
            records=records,
        )

    async def _get(
        self,
        client: httpx.AsyncClient,
        *,
        params: dict[str, str],
    ) -> httpx.Response:
        try:
            response = await client.get(
                f"{self.base_url}/studies",
                params=params,
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as error:
            raise ClinicalTrialsTimeoutError(timeout_seconds=self.timeout_seconds) from error
        except httpx.RequestError as error:
            raise ClinicalTrialsNetworkError("ClinicalTrials.gov 网络请求失败") from error

        if not response.is_success:
            raise ClinicalTrialsHTTPError(status_code=response.status_code)
        return response

    @classmethod
    def _parse_search_response(
        cls,
        response: httpx.Response,
    ) -> tuple[int, list[EvidenceRecord]]:
        try:
            envelope = response.json()
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ClinicalTrialsResponseError(response_error_code="invalid_search_json") from error

        if not isinstance(envelope, dict):
            raise ClinicalTrialsResponseError(response_error_code="invalid_search_shape")
        raw_total = envelope.get("totalCount")
        raw_studies = envelope.get("studies")
        if (
            not isinstance(raw_total, int)
            or isinstance(raw_total, bool)
            or raw_total < 0
            or not isinstance(raw_studies, list)
            or len(raw_studies) > 10
            or raw_total < len(raw_studies)
        ):
            raise ClinicalTrialsResponseError(response_error_code="invalid_search_shape")

        records: list[EvidenceRecord] = []
        seen_ids: set[str] = set()
        for raw_study in raw_studies:
            record = cls._parse_study(raw_study)
            if record.source_id in seen_ids:
                raise ClinicalTrialsResponseError(response_error_code="duplicate_study_record")
            seen_ids.add(record.source_id)
            records.append(record)
        return raw_total, records

    @classmethod
    def _parse_study(cls, raw_study: Any) -> EvidenceRecord:
        try:
            protocol = raw_study["protocolSection"]
            identification = protocol["identificationModule"]
            nct_id = identification["nctId"]
            title = identification.get("officialTitle") or identification["briefTitle"]
            description = protocol.get("descriptionModule", {})
            abstract = description.get("briefSummary")
            status_module = protocol.get("statusModule", {})
            first_posted = status_module.get("studyFirstPostDateStruct", {})
            published_date = first_posted.get("date")
        except (AttributeError, KeyError, TypeError) as error:
            raise ClinicalTrialsResponseError(response_error_code="invalid_study_record") from error

        if (
            not isinstance(nct_id, str)
            or _NCT_ID_PATTERN.fullmatch(nct_id) is None
            or not isinstance(title, str)
            or not title.strip()
            or (abstract is not None and not isinstance(abstract, str))
            or (published_date is not None and not isinstance(published_date, str))
        ):
            raise ClinicalTrialsResponseError(response_error_code="invalid_study_record")

        try:
            return EvidenceRecord(
                source_id=nct_id,
                source_url=f"{CLINICAL_TRIALS_RECORD_BASE_URL}/{nct_id}",
                source=EvidenceSource.CLINICAL_TRIALS,
                title=title,
                abstract=abstract,
                published_date=published_date,
            )
        except ValidationError as error:
            raise ClinicalTrialsResponseError(response_error_code="invalid_study_record") from error
