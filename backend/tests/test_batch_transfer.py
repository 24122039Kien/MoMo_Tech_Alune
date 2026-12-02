"""
One sentence, several people ("chuyển cho Khoa 100 nghìn và Lan 200 nghìn"). It saves the user
from saying and starting each transfer, and changes no rule: every person is an action of
their own, classified and confirmed exactly like the same transfer made alone (levels A-D,
PIN, their own transaction, taken from the balance when it is done).
"""

import pytest

from alune import actions as service
from alune.db import get_sessionmaker
from alune.models import ActionRow
from alune.voice import Contact, parse_many
from tests.test_api_session_actions import PIN, balance, client, later, login, transfer  # noqa: F401
from tests.test_money_rules import act, code, confirm

# ----- the endpoint ----- #


def batch(client, headers, *items):  # noqa: F811
    body = {"transfers": [dict(type="transfer", **item) for item in items]}
    return client.post("/api/actions/batch", headers=headers, json=body)


def known(client, headers, monkeypatch, *people) -> None:  # noqa: F811
    """Each person has received one transfer from this session, so they are known."""
    for name, account in people:
        first = transfer(client, headers, 100_000, name, account).json()
        later(monkeypatch, 11)
        assert confirm(client, headers, first).status_code == 200


def count_actions() -> int:
    with get_sessionmaker()() as database:
        return database.query(ActionRow).count()


def test_each_person_gets_the_level_the_same_transfer_alone_would_get(
    client,  # noqa: F811
    monkeypatch,
) -> None:
    """No new rule for a batch: two known people and one new person, level by level."""
    headers = login(client)
    known(client, headers, monkeypatch, ("Lan", "1112223334"), ("Khoa", "5556667778"))
    items = [
        dict(amount=1_000_000, recipient_name="Lan", recipient_account="1112223334"),
        dict(amount=1_000_000, recipient_name="Khoa", recipient_account="5556667778"),
        dict(amount=100_000, recipient_name="Hùng", recipient_account="9990001112"),
    ]
    together = batch(client, headers, *items).json()
    alone = [
        transfer(client, headers, i["amount"], i["recipient_name"], i["recipient_account"]).json()
        for i in items
    ]
    assert [a["level"] for a in together] == [a["level"] for a in alone]
    assert [a["reasons_vi"] for a in together] == [a["reasons_vi"] for a in alone]
    assert len({a["params"]["batch_id"] for a in together}) == 1
    assert all("batch_id" not in a["params"] for a in alone)


def test_each_person_is_confirmed_on_their_own(client, monkeypatch) -> None:  # noqa: F811
    headers = login(client)
    start = balance(client, headers)
    first, second = batch(
        client,
        headers,
        dict(amount=100_000, recipient_name="Khoa", recipient_account="5556667778"),
        dict(amount=200_000, recipient_name="Lan", recipient_account="1112223334"),
    ).json()
    later(monkeypatch, 11)
    assert confirm(client, headers, first).status_code == 200
    assert balance(client, headers) == start - 100_000
    assert act(client, headers, second, "cancel").status_code == 200
    assert code(confirm(client, headers, second)) == "already_used"
    assert balance(client, headers) == start - 100_000


def test_the_whole_sentence_must_fit_the_balance_and_then_nothing_is_created(
    client,  # noqa: F811
) -> None:
    headers = login(client)
    half = balance(client, headers) // 2 + 1_000
    before = count_actions()
    refused = batch(
        client,
        headers,
        dict(amount=half, recipient_name="Khoa", recipient_account="5556667778"),
        dict(amount=half, recipient_name="Lan", recipient_account="1112223334"),
    )
    assert refused.status_code == 422 and code(refused) == "insufficient_balance"
    assert count_actions() == before


def test_one_bad_item_creates_nothing(client) -> None:  # noqa: F811
    headers = login(client)
    before = count_actions()
    refused = batch(
        client,
        headers,
        dict(amount=100_000, recipient_name="Khoa", recipient_account="5556667778"),
        dict(amount=100_000),  # no recipient
    )
    assert refused.status_code == 422 and code(refused) == "missing_recipient"
    assert count_actions() == before


@pytest.mark.parametrize("count", [1, 6])
def test_a_sentence_has_two_to_five_people(client, count) -> None:  # noqa: F811
    headers = login(client)
    items = [dict(amount=10_000, recipient_name=f"Bạn {i}") for i in range(count)]
    assert batch(client, headers, *items).status_code == 422


def test_only_transfers_can_be_sent_together(client) -> None:  # noqa: F811
    headers = login(client)
    body = {
        "transfers": [
            {"type": "transfer", "amount": 10_000, "recipient_name": "Khoa"},
            {"type": "piggy_withdraw", "amount": 10_000},
        ]
    }
    refused = client.post("/api/actions/batch", headers=headers, json=body)
    assert refused.status_code == 422 and code(refused) == "not_a_transfer"


# ----- reading the sentence ----- #

BOOK = [Contact("Khoa", "0911111111"), Contact("Lan", "0922222222"), Contact("Minh", "0933333333")]


def people(said: str):
    draft = parse_many(said, BOOK)
    return [(t.recipient_name, t.amount) for t in draft.transfers], draft


def test_each_person_with_their_own_amount() -> None:
    found, draft = people("chuyển cho Khoa 100 nghìn và Lan 200 nghìn")
    assert found == [("Khoa", 100_000), ("Lan", 200_000)]
    assert draft.total == 300_000 and draft.issue_vi is None


def test_a_list_with_commas_and_no_verb_in_front_of_the_second_name() -> None:
    found, _ = people("chuyển Khoa 100k, Lan 200k, Minh 50k")
    assert found == [("Khoa", 100_000), ("Lan", 200_000), ("Minh", 50_000)]


def test_the_amount_after_the_name_and_before_it() -> None:
    found, _ = people("chuyển 100 nghìn cho Khoa và 200 nghìn cho Lan")
    assert found == [("Khoa", 100_000), ("Lan", 200_000)]


def test_each_person_gets_the_same_amount() -> None:
    found, draft = people("chuyển cho Khoa và Lan mỗi người 150 nghìn")
    assert found == [("Khoa", 150_000), ("Lan", 150_000)]
    assert draft.total == 300_000


def test_a_missing_amount_is_asked_not_guessed() -> None:
    _, draft = people("chuyển cho Khoa 100 nghìn và Lan")
    assert draft.transfers[1].missing == ["amount"] and draft.total is None


def test_a_note_belongs_to_the_whole_sentence() -> None:
    _, draft = people("chuyển cho Khoa 100 nghìn và Lan 200 nghìn nội dung tiền lẩu")
    assert [t.note for t in draft.transfers] == ["tiền lẩu", "tiền lẩu"]


def test_one_person_is_still_one_draft() -> None:
    found, draft = people("chuyển cho Khoa 100 nghìn")
    assert found == [("Khoa", 100_000)] and draft.issue_vi is None


def test_and_inside_the_note_is_not_another_person() -> None:
    found, draft = people("chuyển cho Khoa 150 nghìn tiền lẩu và nước")
    assert found == [("Khoa", 150_000)] and draft.issue_vi is None


def test_more_than_five_people_is_refused_with_a_reason() -> None:
    found, draft = people("chuyển Khoa 1k, Lan 1k, Minh 1k, An 1k, Bình 1k, Chi 1k")
    assert found == [] and "5" in draft.issue_vi


def test_a_refusal_in_the_sentence_fills_nothing() -> None:
    found, draft = people("đừng chuyển cho Khoa 100 nghìn và Lan 200 nghìn")
    assert found == [] and draft.issue_vi


# ----- a failure leaves nothing half done ----- #


def test_a_confirm_that_fails_halfway_changes_nothing_and_can_be_tried_again(
    client,  # noqa: F811
    monkeypatch,
) -> None:
    headers = login(client)
    start = balance(client, headers)
    action = transfer(client, headers, 600_000).json()
    later(monkeypatch, 11)
    real = service._execute

    def broken(*args, **kwargs):
        raise RuntimeError("the wallet could not be written")

    monkeypatch.setattr(service, "_execute", broken)
    assert confirm(client, headers, action).status_code == 500  # the app answers, it does not hang
    assert balance(client, headers) == start  # no money moved
    monkeypatch.setattr(service, "_execute", real)
    assert confirm(client, headers, action).status_code == 200  # still pending, so it can go on
    assert balance(client, headers) == start - 600_000


def test_when_the_second_person_cannot_be_paid_the_first_stays_paid_and_the_second_is_refused(
    client,  # noqa: F811
    monkeypatch,
) -> None:
    """Each transfer is a transaction of its own: done and taken from the balance, or not at all."""
    headers = login(client)
    start = balance(client, headers)
    first, second = batch(
        client,
        headers,
        dict(amount=1_000_000, recipient_name="Khoa", recipient_account="5556667778"),
        dict(amount=1_000_000, recipient_name="Lan", recipient_account="1112223334"),
    ).json()
    spent_elsewhere = transfer(client, headers, 1_000_000, "Minh", "9990001112").json()
    later(monkeypatch, 11)
    assert confirm(client, headers, spent_elsewhere).status_code == 200
    assert confirm(client, headers, first).status_code == 200
    refused = confirm(client, headers, second)
    assert refused.status_code == 422 and code(refused) == "insufficient_balance"
    assert balance(client, headers) == start - 2_000_000  # the refused one took nothing
