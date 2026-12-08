import asyncio
from collections import deque

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from starlette.types import Message, Receive, Scope, Send

from payment_ledger.config import Settings
from payment_ledger.main import create_app
from payment_ledger.request_body import MAX_REQUEST_BYTES, RequestBodyLimit


@pytest.mark.parametrize(
    ("frames", "headers", "expected_status", "expected_body", "read_count"),
    [
        ([b"1234"], [], 200, b"1234", 1),
        ([b"12", b"34"], [], 200, b"1234", 2),
        ([b"12", b"345"], [], 413, None, 2),
        ([b"12345"], [(b"content-length", b"5")], 413, None, 0),
    ],
)
def test_request_body_policy(
    frames: list[bytes],
    headers: list[tuple[bytes, bytes]],
    expected_status: int,
    expected_body: bytes | None,
    read_count: int,
) -> None:
    requests = deque(
        {"type": "http.request", "body": frame, "more_body": index < len(frames) - 1}
        for index, frame in enumerate(frames)
    )
    responses: list[Message] = []
    accepted: list[bytes] = []
    reads = 0

    async def receive() -> Message:
        nonlocal reads
        reads += 1
        return requests.popleft()

    async def send(message: Message) -> None:
        responses.append(message)

    async def handler(_: Scope, read: Receive, write: Send) -> None:
        message = await read()
        accepted.append(message["body"])
        await write({"type": "http.response.start", "status": 200, "headers": []})
        await write({"type": "http.response.body", "body": b""})

    asyncio.run(
        RequestBodyLimit(handler, max_bytes=4)(
            {"type": "http", "method": "POST", "headers": headers}, receive, send
        )
    )
    assert responses[0]["status"] == expected_status
    assert accepted == ([] if expected_body is None else [expected_body])
    assert reads == read_count


def test_application_rejects_excess_body_before_running_auth_route() -> None:
    settings = Settings(db_host="invalid.invalid", db_password=SecretStr("test-only"))
    with TestClient(create_app(settings)) as client:
        response = client.post(
            "/auth/login",
            content=b"x" * (MAX_REQUEST_BYTES + 1),
            headers={"content-type": "application/json"},
        )
    assert response.status_code == 413
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"detail": "Payload too large"}
