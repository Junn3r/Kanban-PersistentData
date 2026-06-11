from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Priority = Literal["low", "medium", "high", "urgent"]
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Card(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    details: str
    labels: list[str] = Field(default_factory=list)
    priority: Optional[Priority] = None
    due_date: Optional[str] = None
    assignee: Optional[str] = None

    @field_validator("labels")
    @classmethod
    def _labels_clean(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for label in value:
            if not isinstance(label, str):
                raise ValueError("Labels must be strings.")
            stripped = label.strip()
            if not stripped:
                continue
            if len(stripped) > 40:
                raise ValueError("Labels must be 40 characters or fewer.")
            if stripped not in seen:
                seen.add(stripped)
                cleaned.append(stripped)
        return cleaned

    @field_validator("due_date")
    @classmethod
    def _due_date_format(cls, value: Optional[str]) -> Optional[str]:
        if value is None or value == "":
            return None
        if not ISO_DATE_RE.match(value):
            raise ValueError("due_date must be in YYYY-MM-DD format.")
        return value

    @field_validator("assignee")
    @classmethod
    def _assignee_clean(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            return None
        if len(stripped) > 80:
            raise ValueError("Assignee must be 80 characters or fewer.")
        return stripped


class Column(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    cardIds: list[str]


class Board(BaseModel):
    model_config = ConfigDict(extra="forbid")

    columns: list[Column]
    cards: dict[str, Card]

    @model_validator(mode="after")
    def validate_card_references(self) -> "Board":
        for card_id, card in self.cards.items():
            if card.id != card_id:
                raise ValueError("Card ids must match their cards object keys.")

        missing_card_ids = [
            card_id
            for column in self.columns
            for card_id in column.cardIds
            if card_id not in self.cards
        ]
        if missing_card_ids:
            raise ValueError("Column cardIds must reference existing cards.")

        seen: set[str] = set()
        for column in self.columns:
            for card_id in column.cardIds:
                if card_id in seen:
                    raise ValueError(
                        f"Card {card_id} appears in more than one column."
                    )
                seen.add(card_id)

        for card_id in self.cards:
            if card_id not in seen:
                raise ValueError(
                    f"Card {card_id} is not listed in any column.cardIds"
                )

        return self


class BoardSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    title: str
    column_count: int
    card_count: int
    created_at: str
    updated_at: str


class BoardCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    board: Optional[Board] = None


class BoardUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    board: Optional[Board] = None


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=8, max_length=200)
    email: Optional[str] = Field(default=None, max_length=200)
    display_name: Optional[str] = Field(default=None, max_length=80)

    @field_validator("email")
    @classmethod
    def _email_format(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            return None
        if not EMAIL_RE.match(stripped):
            raise ValueError("email is not a valid address.")
        return stripped.lower()

    @field_validator("username")
    @classmethod
    def _username_chars(cls, value: str) -> str:
        stripped = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9_.-]{3,40}", stripped):
            raise ValueError(
                "Username must be 3-40 chars of letters, digits, dot, dash, underscore."
            )
        return stripped


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str
    password: str


class UserPublic(BaseModel):
    id: int
    username: str
    display_name: str
    email: Optional[str] = None
