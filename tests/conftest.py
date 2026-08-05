"""全量自动测试的默认离线边界。"""

import socket

import pytest


@pytest.fixture(autouse=True)
def block_external_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """禁止测试建立真实 TCP 连接；HTTP 测试必须注入 MockTransport。"""

    def reject_connection(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("automated tests must not open network connections")

    monkeypatch.setattr(socket, "create_connection", reject_connection)
    monkeypatch.setattr(socket.socket, "connect", reject_connection)
    monkeypatch.setattr(socket.socket, "connect_ex", reject_connection)
