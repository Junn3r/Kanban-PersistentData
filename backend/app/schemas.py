from pydantic import BaseModel, ConfigDict, model_validator


class Card(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    details: str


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

        return self
