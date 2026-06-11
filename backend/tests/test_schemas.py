import pytest
from pydantic import ValidationError

from app.schemas import Board, Card


def _card(id_: str, **overrides) -> dict:
    base = {"id": id_, "title": "T", "details": "d"}
    base.update(overrides)
    return base


def test_card_defaults_to_empty_metadata() -> None:
    card = Card.model_validate(_card("c1"))
    assert card.labels == []
    assert card.priority is None
    assert card.due_date is None
    assert card.assignee is None


def test_card_labels_strip_and_dedupe() -> None:
    card = Card.model_validate(_card("c1", labels=["  urgent  ", "urgent", "backend", ""]))
    assert card.labels == ["urgent", "backend"]


def test_card_labels_reject_long() -> None:
    with pytest.raises(ValidationError):
        Card.model_validate(_card("c1", labels=["x" * 41]))


def test_card_priority_validation() -> None:
    for priority in ("low", "medium", "high", "urgent"):
        card = Card.model_validate(_card("c1", priority=priority))
        assert card.priority == priority
    with pytest.raises(ValidationError):
        Card.model_validate(_card("c1", priority="critical"))


def test_card_due_date_format() -> None:
    card = Card.model_validate(_card("c1", due_date="2026-12-31"))
    assert card.due_date == "2026-12-31"

    none_card = Card.model_validate(_card("c1", due_date=None))
    assert none_card.due_date is None

    empty_card = Card.model_validate(_card("c1", due_date=""))
    assert empty_card.due_date is None

    with pytest.raises(ValidationError):
        Card.model_validate(_card("c1", due_date="next friday"))


def test_card_assignee_clean() -> None:
    card = Card.model_validate(_card("c1", assignee="  alice  "))
    assert card.assignee == "alice"

    none_card = Card.model_validate(_card("c1", assignee=""))
    assert none_card.assignee is None


def test_board_validation_catches_duplicate_card_across_columns() -> None:
    with pytest.raises(ValidationError):
        Board.model_validate(
            {
                "columns": [
                    {"id": "a", "title": "A", "cardIds": ["c1"]},
                    {"id": "b", "title": "B", "cardIds": ["c1"]},
                ],
                "cards": {"c1": _card("c1")},
            }
        )


def test_board_validation_catches_orphan_card() -> None:
    with pytest.raises(ValidationError):
        Board.model_validate(
            {
                "columns": [{"id": "a", "title": "A", "cardIds": []}],
                "cards": {"orphan": _card("orphan")},
            }
        )


def test_board_validation_catches_dangling_card_id() -> None:
    with pytest.raises(ValidationError):
        Board.model_validate(
            {
                "columns": [{"id": "a", "title": "A", "cardIds": ["missing"]}],
                "cards": {},
            }
        )


def test_board_accepts_enriched_cards() -> None:
    board = Board.model_validate(
        {
            "columns": [{"id": "a", "title": "A", "cardIds": ["c1"]}],
            "cards": {
                "c1": _card(
                    "c1",
                    labels=["ops"],
                    priority="urgent",
                    due_date="2027-01-15",
                    assignee="bob",
                )
            },
        }
    )
    assert board.cards["c1"].priority == "urgent"
