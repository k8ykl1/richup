"""board.py — Verified 40-space Richup.io Classic board definition and fixed ownership."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional, Tuple


class SpaceType(Enum):
    START = "start"
    CITY = "city"
    AIRPORT = "airport"
    COMPANY = "company"
    TREASURE = "treasure"
    SURPRISE = "surprise"
    INCOME_TAX = "income_tax"
    LUXURY_TAX = "luxury_tax"
    PRISON = "prison"
    VACATION = "vacation"
    GO_TO_PRISON = "go_to_prison"


class ColorGroup(Enum):
    BRAZIL = "brazil"
    ISRAEL = "israel"
    ITALY = "italy"
    GERMANY = "germany"
    CHINA = "china"
    FRANCE = "france"
    UK = "uk"
    USA = "usa"
    AIRPORT = "airport"
    COMPANY = "company"


@dataclass(frozen=True)
class PropertySpec:
    name: str
    space_index: int
    group: ColorGroup
    price: int
    base_rent: int
    property_type: SpaceType


@dataclass(frozen=True)
class BoardSpace:
    index: int
    name: str
    space_type: SpaceType
    property_spec: Optional[PropertySpec] = None
    tax_amount: Optional[int] = None
    tax_rate: Optional[float] = None


BOARD_SIZE: int = 40
START_INDEX: int = 0
PRISON_INDEX: int = 10
VACATION_INDEX: int = 20
GO_TO_PRISON_INDEX: int = 30

AIRPORT_INDICES: Tuple[int, ...] = (5, 15, 25, 35)
COMPANY_INDICES: Tuple[int, ...] = (12, 28)

AIRPORT_RENTS: Tuple[int, int, int, int] = (25, 50, 100, 200)
COMPANY_MULTIPLIERS: Tuple[int, int] = (4, 10)


def _city(index: int, name: str, group: ColorGroup, price: int, base_rent: int) -> BoardSpace:
    spec = PropertySpec(
        name=name,
        space_index=index,
        group=group,
        price=price,
        base_rent=base_rent,
        property_type=SpaceType.CITY,
    )
    return BoardSpace(index=index, name=name, space_type=SpaceType.CITY, property_spec=spec)


def _airport(index: int, name: str) -> BoardSpace:
    spec = PropertySpec(
        name=name,
        space_index=index,
        group=ColorGroup.AIRPORT,
        price=200,
        base_rent=0,
        property_type=SpaceType.AIRPORT,
    )
    return BoardSpace(index=index, name=name, space_type=SpaceType.AIRPORT, property_spec=spec)


def _company(index: int, name: str) -> BoardSpace:
    spec = PropertySpec(
        name=name,
        space_index=index,
        group=ColorGroup.COMPANY,
        price=150,
        base_rent=0,
        property_type=SpaceType.COMPANY,
    )
    return BoardSpace(index=index, name=name, space_type=SpaceType.COMPANY, property_spec=spec)


# Verified 40-space Richup.io Classic board (clockwise, zero-based indices 0..39).
BOARD_SPACES: Tuple[BoardSpace, ...] = (
    # Top row: 0 -> 10
    BoardSpace(0, "Start", SpaceType.START),
    _city(1, "Salvador", ColorGroup.BRAZIL, 60, 2),
    BoardSpace(2, "Treasure", SpaceType.TREASURE),
    _city(3, "Rio", ColorGroup.BRAZIL, 60, 4),
    BoardSpace(4, "Income Tax", SpaceType.INCOME_TAX, tax_rate=0.10),
    _airport(5, "TLV Airport"),
    _city(6, "Tel Aviv", ColorGroup.ISRAEL, 100, 6),
    BoardSpace(7, "Surprise", SpaceType.SURPRISE),
    _city(8, "Haifa", ColorGroup.ISRAEL, 100, 6),
    _city(9, "Jerusalem", ColorGroup.ISRAEL, 120, 8),
    BoardSpace(10, "In Prison / Passing by", SpaceType.PRISON),
    # Right column: 11 -> 19
    _city(11, "Venice", ColorGroup.ITALY, 140, 10),
    _company(12, "Electric Company"),
    _city(13, "Milan", ColorGroup.ITALY, 140, 10),
    _city(14, "Rome", ColorGroup.ITALY, 160, 12),
    _airport(15, "MUC Airport"),
    _city(16, "Frankfurt", ColorGroup.GERMANY, 180, 14),
    BoardSpace(17, "Treasure", SpaceType.TREASURE),
    _city(18, "Munich", ColorGroup.GERMANY, 180, 14),
    _city(19, "Berlin", ColorGroup.GERMANY, 200, 16),
    # Bottom row: 20 -> 30
    BoardSpace(20, "Vacation", SpaceType.VACATION),
    _city(21, "Shenzhen", ColorGroup.CHINA, 220, 18),
    BoardSpace(22, "Surprise", SpaceType.SURPRISE),
    _city(23, "Beijing", ColorGroup.CHINA, 220, 18),
    _city(24, "Shanghai", ColorGroup.CHINA, 240, 20),
    _airport(25, "CDG Airport"),
    _city(26, "Lyon", ColorGroup.FRANCE, 260, 22),
    _city(27, "Toulouse", ColorGroup.FRANCE, 260, 22),
    _company(28, "Water Company"),
    _city(29, "Paris", ColorGroup.FRANCE, 280, 24),
    BoardSpace(30, "Go to Prison", SpaceType.GO_TO_PRISON),
    # Left column: 31 -> 39
    _city(31, "Liverpool", ColorGroup.UK, 300, 26),
    _city(32, "Manchester", ColorGroup.UK, 300, 26),
    BoardSpace(33, "Treasure", SpaceType.TREASURE),
    _city(34, "London", ColorGroup.UK, 320, 28),
    _airport(35, "JFK Airport"),
    BoardSpace(36, "Surprise", SpaceType.SURPRISE),
    _city(37, "San Francisco", ColorGroup.USA, 350, 35),
    BoardSpace(38, "Luxury Tax", SpaceType.LUXURY_TAX, tax_amount=75),
    _city(39, "New York", ColorGroup.USA, 400, 50),
)

PROPERTIES_BY_NAME: Dict[str, PropertySpec] = {
    space.property_spec.name: space.property_spec
    for space in BOARD_SPACES
    if space.property_spec is not None
}

PROPERTIES_BY_INDEX: Dict[int, PropertySpec] = {
    space.index: space.property_spec
    for space in BOARD_SPACES
    if space.property_spec is not None
}

GROUP_TO_INDICES: Dict[ColorGroup, Tuple[int, ...]] = {
    group: tuple(
        space.index
        for space in BOARD_SPACES
        if space.property_spec is not None and space.property_spec.group == group
    )
    for group in ColorGroup
}

# Fixed scenario ownership from the specification (15 Pink + 13 Yellow = all 28 properties).
FIXED_PINK_PROPERTIES: Tuple[str, ...] = (
    "Salvador",
    "Tel Aviv",
    "Haifa",
    "Milan",
    "Munich",
    "Berlin",
    "Shenzhen",
    "Shanghai",
    "Lyon",
    "Paris",
    "London",
    "New York",
    "JFK Airport",
    "Electric Company",
    "Water Company",
)

FIXED_YELLOW_PROPERTIES: Tuple[str, ...] = (
    "Rio",
    "Jerusalem",
    "Venice",
    "Rome",
    "Frankfurt",
    "Beijing",
    "Toulouse",
    "Liverpool",
    "Manchester",
    "San Francisco",
    "TLV Airport",
    "MUC Airport",
    "CDG Airport",
)


def build_fixed_ownership_map() -> Dict[int, str]:
    """Return a space_index -> owner_name mapping for the fixed Pink vs Yellow scenario."""
    ownership: Dict[int, str] = {}
    for prop_name in FIXED_PINK_PROPERTIES:
        ownership[PROPERTIES_BY_NAME[prop_name].space_index] = "pink"
    for prop_name in FIXED_YELLOW_PROPERTIES:
        idx = PROPERTIES_BY_NAME[prop_name].space_index
        if idx in ownership:
            raise ValueError(f"Property {prop_name!r} assigned to multiple owners.")
        ownership[idx] = "yellow"
    return ownership


def _verify_board_integrity() -> None:
    assert len(BOARD_SPACES) == BOARD_SIZE, "Board must contain exactly 40 spaces."
    for expected_idx, space in enumerate(BOARD_SPACES):
        assert space.index == expected_idx, f"Space index mismatch at {expected_idx}."
    assert len(PROPERTIES_BY_INDEX) == 28, "Board must contain exactly 28 properties."
    fixed_map = build_fixed_ownership_map()
    assert set(fixed_map.keys()) == set(PROPERTIES_BY_INDEX.keys()), (
        "Fixed ownership must partition all 28 properties."
    )


_verify_board_integrity()