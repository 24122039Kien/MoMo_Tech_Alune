"""Receipt scanning goes through the gateway and never invents numbers (ARCHITECTURE.md D5)."""

import asyncio

import pytest

from alune import receipts
from alune.errors import AluneError
from alune.llm.providers.types import ChatResult
from alune.receipts import ReceiptRead
from tests.test_api_session_actions import client, login  # noqa: F401

IMAGE = "data:image/jpeg;base64," + "A" * 40


class FakeGateway:
    def __init__(self, read: ReceiptRead | None):
        self.read = read
        self.calls: list[tuple[str, list]] = []

    async def chat(self, role, request):
        self.calls.append((role, request.messages))
        if self.read is None:  # every model failed: the chain ended with the template
            return ChatResult(message=None, provider="template", model="")
        return ChatResult(
            message={"role": "assistant", "content": self.read.model_dump_json()},
            provider="fake",
            model="m",
            parsed=self.read,
        )


@pytest.fixture
def gateway(monkeypatch):
    def install(read: ReceiptRead | None) -> FakeGateway:
        fake = FakeGateway(read)
        monkeypatch.setattr(receipts, "get_gateway", lambda: fake)
        return fake

    return install


def test_a_readable_receipt_becomes_a_draft(gateway) -> None:
    read = ReceiptRead(
        kind="expense", amount=65_000, counterparty="  Quán cơm  ", category="food",
        items=["Cơm gà", "Trà đá", "x", "y", "z"], confidence=0.9,
    )  # fmt: skip
    fake = gateway(read)
    draft = asyncio.run(receipts.scan(IMAGE, "image/jpeg"))
    assert (draft.amount, draft.counterparty, draft.category) == (65_000, "Quán cơm", "food")
    assert len(draft.items) == 4
    role, messages = fake.calls[0]
    assert role == "vision"
    # Only the base64 part is sent, inside a data URL the provider reads
    image = messages[-1]["content"][-1]["image_url"]["url"]
    assert image == "data:image/jpeg;base64," + "A" * 40


def test_an_unknown_category_falls_back_to_other(gateway) -> None:
    gateway(ReceiptRead(kind="weird", amount=10_000, counterparty="X", category="casino"))
    draft = asyncio.run(receipts.scan(IMAGE, "image/png"))
    assert (draft.kind, draft.category) == ("expense", "other")


@pytest.mark.parametrize(
    "read",
    [None, ReceiptRead(kind="expense", amount=0, counterparty="?", category="other")],
)
def test_no_reading_is_an_error_not_made_up_numbers(gateway, read) -> None:
    gateway(read)
    with pytest.raises(AluneError) as error:
        asyncio.run(receipts.scan(IMAGE, "image/jpeg"))
    assert error.value.code == "receipt_unreadable"


def test_other_file_types_are_not_sent(gateway) -> None:
    fake = gateway(None)
    with pytest.raises(AluneError) as error:
        asyncio.run(receipts.scan(IMAGE, "application/pdf"))
    assert error.value.code == "receipt_unsupported"
    assert fake.calls == []


def test_the_route_answers_with_the_error_code(client, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setattr(receipts, "get_gateway", lambda: FakeGateway(None))
    res = client.post(
        "/api/receipt/scan",
        json={"image_base64": IMAGE, "mime_type": "image/jpeg"},
        headers=login(client),
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "receipt_unreadable"
