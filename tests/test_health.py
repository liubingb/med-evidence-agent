import httpx
import pytest
from pydantic import ValidationError

from med_evidence_agent.api import HealthResponse, create_app, get_runtime_resources


async def test_healthz_returns_only_the_versioned_ready_contract() -> None:
    test_app = create_app()
    test_app.dependency_overrides[get_runtime_resources] = lambda: object()
    transport = httpx.ASGITransport(app=test_app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"schema_version": "health-v1", "status": "ready"}
    assert response.headers["content-type"] == "application/json"


async def test_healthz_without_completed_lifespan_returns_stable_503() -> None:
    test_app = create_app()
    transport = httpx.ASGITransport(app=test_app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/healthz")

    assert response.status_code == 503
    assert response.json() == {"detail": {"status": "runtime_not_ready"}}


@pytest.mark.parametrize("not_ready_count", [1, 2])
async def test_healthz_transitions_from_ready_to_not_ready_and_back(
    not_ready_count: int,
) -> None:
    test_app = create_app()
    transport = httpx.ASGITransport(app=test_app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        test_app.dependency_overrides[get_runtime_resources] = lambda: object()
        ready = await client.get("/healthz")
        assert ready.status_code == 200
        assert ready.json() == {"schema_version": "health-v1", "status": "ready"}

        del test_app.dependency_overrides[get_runtime_resources]
        for _ in range(not_ready_count):
            not_ready = await client.get("/healthz")
            assert not_ready.status_code == 503
            assert not_ready.json() == {"detail": {"status": "runtime_not_ready"}}

        test_app.dependency_overrides[get_runtime_resources] = lambda: object()
        recovered = await client.get("/healthz")
        assert recovered.status_code == 200
        assert recovered.json() == {"schema_version": "health-v1", "status": "ready"}


def test_health_response_contract_rejects_extra_or_changed_fields() -> None:
    with pytest.raises(ValidationError):
        HealthResponse.model_validate(
            {"schema_version": "health-v1", "status": "ready", "api_key": "forbidden"}
        )
    with pytest.raises(ValidationError):
        HealthResponse.model_validate({"schema_version": "health-v2", "status": "ready"})
    with pytest.raises(ValidationError):
        HealthResponse.model_validate({"schema_version": "health-v1", "status": "degraded"})
