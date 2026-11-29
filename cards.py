"""cards.py — Richup.io Surprise and Treasure card definitions and cyclic deck engine."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
import random
from typing import Deque, Dict, List, Optional, Sequence, Tuple

from board import PROPERTIES_BY_NAME, START_INDEX, SpaceType


class DeckType(Enum):
    SURPRISE = "surprise"
    TREASURE = "treasure"


class CardEffect(Enum):
    COLLECT_BANK = "collect_bank"
    PAY_BANK = "pay_bank"
    COLLECT_FROM_EACH_PLAYER = "collect_from_each_player"
    PAY_EACH_PLAYER = "pay_each_player"
    MOVE_TO_SPACE = "move_to_space"
    MOVE_TO_NEXT_TYPE = "move_to_next_type"
    MOVE_RELATIVE = "move_relative"
    GO_TO_PRISON = "go_to_prison"
    PARDON = "pardon"
    REPAIRS = "repairs"


@dataclass(frozen=True)
class Card:
    card_id: str
    deck: DeckType
    text: str
    effect: CardEffect
    amount: int = 0
    target_index: Optional[int] = None
    target_type: Optional[SpaceType] = None
    steps: int = 0
    house_cost: int = 0
    hotel_cost: int = 0
    verified_source: str = "r/Richup community deck transcription"
    has_unverified_nuance: bool = False
    nuance_note: str = ""


# 17 documented Richup.io Surprise cards.
DEFAULT_SURPRISE_CARDS: Tuple[Card, ...] = (
    Card(
        card_id="S01",
        deck=DeckType.SURPRISE,
        text="Advance to the next airport.",
        effect=CardEffect.MOVE_TO_NEXT_TYPE,
        target_type=SpaceType.AIRPORT,
        has_unverified_nuance=True,
        nuance_note=(
            "Card text does not state 2x rent. Defaults to 1x airport rent; "
            "toggle GameConfig.surprise_airport_double_rent=True for classic Monopoly 2x."
        ),
    ),
    Card(
        card_id="S02",
        deck=DeckType.SURPRISE,
        text="Go back 3 steps.",
        effect=CardEffect.MOVE_RELATIVE,
        steps=-3,
    ),
    Card(
        card_id="S03",
        deck=DeckType.SURPRISE,
        text="Advance to Start.",
        effect=CardEffect.MOVE_TO_SPACE,
        target_index=START_INDEX,
        has_unverified_nuance=True,
        nuance_note=(
            "Richup.io awards $300 on landing on Start vs $200 passing Start. "
            "Whether card-driven 'Advance to Start' pays $300 or $200 is configurable "
            "via GameConfig.card_advance_to_start_bonus."
        ),
    ),
    Card(
        card_id="S04",
        deck=DeckType.SURPRISE,
        text="Pay tax of $20.",
        effect=CardEffect.PAY_BANK,
        amount=20,
    ),
    Card(
        card_id="S05",
        deck=DeckType.SURPRISE,
        text="Advance to the next company.",
        effect=CardEffect.MOVE_TO_NEXT_TYPE,
        target_type=SpaceType.COMPANY,
        has_unverified_nuance=True,
        nuance_note=(
            "Card text does not state forced 10x reroll. Defaults to standard company rent "
            "using current dice roll; toggle GameConfig.surprise_company_reroll_10x=True "
            "for classic Monopoly 10x reroll."
        ),
    ),
    Card(
        card_id="S06",
        deck=DeckType.SURPRISE,
        text="Stock agency pays you dividend of $60.",
        effect=CardEffect.COLLECT_BANK,
        amount=60,
    ),
    Card(
        card_id="S07",
        deck=DeckType.SURPRISE,
        text="Got a Pardon card from the surprises stack.",
        effect=CardEffect.PARDON,
        verified_source="Richup.io game log + r/Richup community deck transcription",
    ),
    Card(
        card_id="S08",
        deck=DeckType.SURPRISE,
        text="Go to prison.",
        effect=CardEffect.GO_TO_PRISON,
    ),
    Card(
        card_id="S09",
        deck=DeckType.SURPRISE,
        text="Advance to Shanghai.",
        effect=CardEffect.MOVE_TO_SPACE,
        target_index=PROPERTIES_BY_NAME["Shanghai"].space_index,
    ),
    Card(
        card_id="S10",
        deck=DeckType.SURPRISE,
        text="You have a new investment. Receive $150.",
        effect=CardEffect.COLLECT_BANK,
        amount=150,
    ),
    Card(
        card_id="S11",
        deck=DeckType.SURPRISE,
        text="You lost a bet. Pay each player $50.",
        effect=CardEffect.PAY_EACH_PLAYER,
        amount=50,
    ),
    Card(
        card_id="S12",
        deck=DeckType.SURPRISE,
        text="Advance to Venice.",
        effect=CardEffect.MOVE_TO_SPACE,
        target_index=PROPERTIES_BY_NAME["Venice"].space_index,
        verified_source="Richup.io screenshot game log + r/Richup community deck transcription",
    ),
    Card(
        card_id="S13",
        deck=DeckType.SURPRISE,
        text="Have a redesign for your properties. Pay $25 for each house and $100 for each hotel.",
        effect=CardEffect.REPAIRS,
        house_cost=25,
        hotel_cost=100,
    ),
    Card(
        card_id="S14",
        deck=DeckType.SURPRISE,
        text="From a scholarship you get $100.",
        effect=CardEffect.COLLECT_BANK,
        amount=100,
    ),
    Card(
        card_id="S15",
        deck=DeckType.SURPRISE,
        text="Take a trip to TLV Airport.",
        effect=CardEffect.MOVE_TO_SPACE,
        target_index=PROPERTIES_BY_NAME["TLV Airport"].space_index,
    ),
    Card(
        card_id="S16",
        deck=DeckType.SURPRISE,
        text="Your cousin needs some financial assistance. Pay $50.",
        effect=CardEffect.PAY_BANK,
        amount=50,
    ),
    Card(
        card_id="S17",
        deck=DeckType.SURPRISE,
        text="Advance to New York.",
        effect=CardEffect.MOVE_TO_SPACE,
        target_index=PROPERTIES_BY_NAME["New York"].space_index,
    ),
)

# Community-documented Richup.io Treasure cards.
# NOTE: Community transcription lists 17 Treasure cards (versus the 16-card count referenced
# in the specification). None are dropped silently; pass a custom 16-card subset via
# GameConfig.treasure_cards once the exact excluded card is confirmed.
DEFAULT_TREASURE_CARDS: Tuple[Card, ...] = (
    Card(
        card_id="T01",
        deck=DeckType.TREASURE,
        text="Happy holidays - receive $20.",
        effect=CardEffect.COLLECT_BANK,
        amount=20,
    ),
    Card(
        card_id="T02",
        deck=DeckType.TREASURE,
        text="From trading stocks you earned $50.",
        effect=CardEffect.COLLECT_BANK,
        amount=50,
    ),
    Card(
        card_id="T03",
        deck=DeckType.TREASURE,
        text="You received $100 from your sibling.",
        effect=CardEffect.COLLECT_BANK,
        amount=100,
    ),
    Card(
        card_id="T04",
        deck=DeckType.TREASURE,
        text="Advance to Start.",
        effect=CardEffect.MOVE_TO_SPACE,
        target_index=START_INDEX,
        has_unverified_nuance=True,
        nuance_note="See S03 regarding $300 landing vs $200 passing Start payout.",
    ),
    Card(
        card_id="T05",
        deck=DeckType.TREASURE,
        text="Go to prison.",
        effect=CardEffect.GO_TO_PRISON,
    ),
    Card(
        card_id="T06",
        deck=DeckType.TREASURE,
        text="From gift cards you get $100.",
        effect=CardEffect.COLLECT_BANK,
        amount=100,
        has_unverified_nuance=True,
        nuance_note="17 Treasure cards exist in community dump vs 16 expected; verify deck membership.",
    ),
    Card(
        card_id="T07",
        deck=DeckType.TREASURE,
        text="You found a wallet containing some cash. Collect $200.",
        effect=CardEffect.COLLECT_BANK,
        amount=200,
    ),
    Card(
        card_id="T08",
        deck=DeckType.TREASURE,
        text="You have won third prize in a lottery. Collect $15.",
        effect=CardEffect.COLLECT_BANK,
        amount=15,
    ),
    Card(
        card_id="T09",
        deck=DeckType.TREASURE,
        text="It's time to renovate your properties. Pay $30 per house and $120 per hotel you own.",
        effect=CardEffect.REPAIRS,
        house_cost=30,
        hotel_cost=120,
    ),
    Card(
        card_id="T10",
        deck=DeckType.TREASURE,
        text="Beneficial business decisions. You made a profit of $25.",
        effect=CardEffect.COLLECT_BANK,
        amount=25,
    ),
    Card(
        card_id="T11",
        deck=DeckType.TREASURE,
        text="Tax refund. Collect $100.",
        effect=CardEffect.COLLECT_BANK,
        amount=100,
        verified_source="Richup.io game log + r/Richup community deck transcription",
    ),
    Card(
        card_id="T12",
        deck=DeckType.TREASURE,
        text="Your phone died. Pay $50 for a repair.",
        effect=CardEffect.PAY_BANK,
        amount=50,
    ),
    Card(
        card_id="T13",
        deck=DeckType.TREASURE,
        text="Got a Pardon card from the treasures stack.",
        effect=CardEffect.PARDON,
    ),
    Card(
        card_id="T14",
        deck=DeckType.TREASURE,
        text="You host a party. Collect $50 from every player for equipment.",
        effect=CardEffect.COLLECT_FROM_EACH_PLAYER,
        amount=50,
    ),
    Card(
        card_id="T15",
        deck=DeckType.TREASURE,
        text="Your car has ran out of gas. Pay $50.",
        effect=CardEffect.PAY_BANK,
        amount=50,
    ),
    Card(
        card_id="T16",
        deck=DeckType.TREASURE,
        text="Happy birthday! Collect $10 from every player.",
        effect=CardEffect.COLLECT_FROM_EACH_PLAYER,
        amount=10,
        verified_source="Richup.io game log + r/Richup community deck transcription",
    ),
    Card(
        card_id="T17",
        deck=DeckType.TREASURE,
        text="Car rental insurance. Pay $60.",
        effect=CardEffect.PAY_BANK,
        amount=60,
    ),
)


class CyclicDeck:
    """Shuffled cyclic card deck where held Pardon cards remain out of rotation until returned."""

    def __init__(self, deck_type: DeckType, cards: Sequence[Card], rng: random.Random) -> None:
        if not cards:
            raise ValueError(f"{deck_type.value} deck cannot be empty.")
        seen_ids = set()
        for card in cards:
            if card.deck != deck_type:
                raise ValueError(
                    f"Card {card.card_id!r} belongs to {card.deck.value}, expected {deck_type.value}."
                )
            if card.card_id in seen_ids:
                raise ValueError(f"Duplicate card_id {card.card_id!r} in {deck_type.value} deck.")
            seen_ids.add(card.card_id)

        self.deck_type: DeckType = deck_type
        self._rng: random.Random = rng
        initial = list(cards)
        self._rng.shuffle(initial)
        self._draw_pile: Deque[Card] = deque(initial)
        self._discard_pile: List[Card] = []
        self._held_cards: Dict[str, Card] = {}

    @property
    def remaining_in_cycle(self) -> int:
        return len(self._draw_pile)

    @property
    def discard_count(self) -> int:
        return len(self._discard_pile)

    @property
    def held_count(self) -> int:
        return len(self._held_cards)

    def draw(self) -> Card:
        """Draw the next card; reshuffle discard pile only once the current cycle is exhausted."""
        if not self._draw_pile:
            if not self._discard_pile:
                raise RuntimeError(f"No cards available to draw in {self.deck_type.value} deck.")
            self._rng.shuffle(self._discard_pile)
            self._draw_pile = deque(self._discard_pile)
            self._discard_pile = []

        card = self._draw_pile.popleft()
        if card.effect == CardEffect.PARDON:
            self._held_cards[card.card_id] = card
        else:
            self._discard_pile.append(card)
        return card

    def return_held_card(self, card: Card) -> None:
        """Return a previously held Pardon card to the discard pile for the next reshuffle."""
        if card.card_id not in self._held_cards:
            raise ValueError(
                f"Card {card.card_id!r} is not currently held from {self.deck_type.value} deck."
            )
        del self._held_cards[card.card_id]
        self._discard_pile.append(card)