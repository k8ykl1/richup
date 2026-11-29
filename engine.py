"""engine.py — Complete 2-player Richup.io game engine (no houses/hotels, no trades)."""

from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Dict, List, Optional, Tuple

from board import (
    AIRPORT_INDICES,
    AIRPORT_RENTS,
    BOARD_SIZE,
    BOARD_SPACES,
    COMPANY_INDICES,
    COMPANY_MULTIPLIERS,
    GROUP_TO_INDICES,
    PRISON_INDEX,
    PROPERTIES_BY_INDEX,
    START_INDEX,
    PropertySpec,
    SpaceType,
    build_fixed_ownership_map,
)
from cards import (
    DEFAULT_SURPRISE_CARDS,
    DEFAULT_TREASURE_CARDS,
    Card,
    CardEffect,
    CyclicDeck,
    DeckType,
)


@dataclass
class PropertyState:
    spec: PropertySpec
    owner: Optional[str] = None
    houses: int = 0
    hotels: int = 0


@dataclass(frozen=True)
class PlayerPolicy:
    """Decision policy for unowned purchases, auctions, and prison escape behavior."""

    buy_cash_reserve: int = 50
    auction_cash_reserve: int = 20
    auction_max_price_ratio: float = 1.0
    set_completion_bonus_ratio: float = 0.25
    prison_strategy: str = "pardon_then_roll"  # "pardon_then_roll" | "pay_or_pardon_immediately" | "roll_only"

    def validate(self) -> None:
        if self.buy_cash_reserve < 0 or self.auction_cash_reserve < 0:
            raise ValueError("Cash reserves must be non-negative.")
        if self.auction_max_price_ratio < 0.0:
            raise ValueError("auction_max_price_ratio must be non-negative.")
        if self.prison_strategy not in ("pardon_then_roll", "pay_or_pardon_immediately", "roll_only"):
            raise ValueError(f"Unsupported prison_strategy: {self.prison_strategy!r}")

    def should_buy(self, player: "Player", prop: PropertySpec, game: "RichupGame") -> bool:
        """Decide whether to buy an unowned property at list price."""
        return player.money - prop.price >= self.buy_cash_reserve

    def max_auction_bid(self, player: "Player", prop: PropertySpec, game: "RichupGame") -> int:
        """Compute the player's maximum bid in an ascending auction."""
        affordable_cap = player.money - self.auction_cash_reserve
        if affordable_cap < game.config.auction_start_bid:
            return 0
        ratio = self.auction_max_price_ratio
        group_indices = GROUP_TO_INDICES[prop.group]
        owned_in_group = sum(
            1 for idx in group_indices if game.properties[idx].owner == player.name
        )
        if prop.property_type == SpaceType.CITY and owned_in_group == len(group_indices) - 1:
            ratio += self.set_completion_bonus_ratio
        valuation = int(prop.price * ratio)
        return max(0, min(affordable_cap, valuation))


@dataclass
class Player:
    name: str
    money: int
    position: int
    in_prison: bool = False
    prison_attempts: int = 0
    pardon_cards: List[Card] = field(default_factory=list)
    bankrupt: bool = False
    skip_next_turn: bool = False
    policy: PlayerPolicy = field(default_factory=PlayerPolicy)


@dataclass(frozen=True)
class GameConfig:
    max_turns: int = 500
    auctions_enabled: bool = False
    auction_start_bid: int = 2
    auction_bid_increment: int = 1
    vacation_cash: bool = False
    vacation_skips_turn: bool = False
    start_pass_bonus: int = 200
    start_land_bonus: int = 300
    card_advance_to_start_bonus: Optional[int] = None  # Defaults to start_land_bonus if None
    prison_bail: int = 50
    no_rent_in_prison: bool = False
    surprise_airport_double_rent: bool = False
    surprise_company_reroll_10x: bool = False
    starting_player: str = "pink"  # "pink" | "yellow" | "random"
    surprise_cards: Optional[Tuple[Card, ...]] = None
    treasure_cards: Optional[Tuple[Card, ...]] = None

    def validate(self) -> None:
        if isinstance(self.max_turns, bool) or not isinstance(self.max_turns, int) or self.max_turns < 1:
            raise ValueError("max_turns must be an integer >= 1.")
        if not isinstance(self.auctions_enabled, bool):
            raise TypeError("auctions_enabled must be a bool.")
        if not isinstance(self.vacation_cash, bool):
            raise TypeError("vacation_cash must be a bool.")
        if not isinstance(self.vacation_skips_turn, bool):
            raise TypeError("vacation_skips_turn must be a bool.")
        if self.auction_start_bid < 1 or self.auction_bid_increment < 1:
            raise ValueError("Auction start bid and increment must be >= 1.")
        if self.start_pass_bonus < 0 or self.start_land_bonus < 0 or self.prison_bail < 0:
            raise ValueError("Start bonuses and prison bail must be non-negative.")
        if self.starting_player not in ("pink", "yellow", "random"):
            raise ValueError("starting_player must be 'pink', 'yellow', or 'random'.")


@dataclass(frozen=True)
class GameResult:
    winner: Optional[str]
    turns_played: int
    end_reason: str  # "bankruptcy" | "max_turns"
    final_money: Dict[str, int]
    final_positions: Dict[str, int]


def _validate_int(value: object, field_name: str, minimum: int, maximum: Optional[int] = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{field_name} must be an int, got {type(value).__name__}.")
    if value < minimum:
        raise ValueError(f"{field_name} must be >= {minimum}, got {value}.")
    if maximum is not None and value > maximum:
        raise ValueError(f"{field_name} must be <= {maximum}, got {value}.")
    return value


class RichupGame:
    """Single-game Richup.io 2-player state machine."""

    def __init__(
        self,
        pink_money: int,
        yellow_money: int,
        pink_position: int,
        yellow_position: int,
        *,
        config: Optional[GameConfig] = None,
        rng: Optional[random.Random] = None,
        ownership_map: Optional[Dict[int, str]] = None,
        pink_policy: Optional[PlayerPolicy] = None,
        yellow_policy: Optional[PlayerPolicy] = None,
        pink_in_prison: bool = False,
        yellow_in_prison: bool = False,
    ) -> None:
        _validate_int(pink_money, "pink_money", 0)
        _validate_int(yellow_money, "yellow_money", 0)
        _validate_int(pink_position, "pink_position", 0, BOARD_SIZE - 1)
        _validate_int(yellow_position, "yellow_position", 0, BOARD_SIZE - 1)

        self.config: GameConfig = config or GameConfig()
        self.config.validate()
        self.rng: random.Random = rng if rng is not None else random.Random()

        p_policy = pink_policy or PlayerPolicy()
        y_policy = yellow_policy or PlayerPolicy()
        p_policy.validate()
        y_policy.validate()

        self.players: Dict[str, Player] = {
            "pink": Player(
                name="pink",
                money=pink_money,
                position=PRISON_INDEX if pink_in_prison else pink_position,
                in_prison=pink_in_prison,
                policy=p_policy,
            ),
            "yellow": Player(
                name="yellow",
                money=yellow_money,
                position=PRISON_INDEX if yellow_in_prison else yellow_position,
                in_prison=yellow_in_prison,
                policy=y_policy,
            ),
        }

        if self.config.starting_player == "random":
            first = self.rng.choice(["pink", "yellow"])
        else:
            first = self.config.starting_player
        second = "yellow" if first == "pink" else "pink"
        self.turn_order: Tuple[str, str] = (first, second)

        initial_ownership = (
            build_fixed_ownership_map() if ownership_map is None else dict(ownership_map)
        )
        self.properties: Dict[int, PropertyState] = {}
        for idx, spec in PROPERTIES_BY_INDEX.items():
            owner = initial_ownership.get(idx)
            if owner is not None and owner not in self.players:
                raise ValueError(f"Unknown owner {owner!r} for property index {idx}.")
            self.properties[idx] = PropertyState(spec=spec, owner=owner, houses=0, hotels=0)

        surprise_cards = (
            self.config.surprise_cards
            if self.config.surprise_cards is not None
            else DEFAULT_SURPRISE_CARDS
        )
        treasure_cards = (
            self.config.treasure_cards
            if self.config.treasure_cards is not None
            else DEFAULT_TREASURE_CARDS
        )
        self.surprise_deck = CyclicDeck(DeckType.SURPRISE, surprise_cards, self.rng)
        self.treasure_deck = CyclicDeck(DeckType.TREASURE, treasure_cards, self.rng)

        self.vacation_pot: int = 0
        self.turns_played: int = 0

    def active_players(self) -> List[Player]:
        return [self.players[name] for name in self.turn_order if not self.players[name].bankrupt]

    def opponent_of(self, player: Player) -> Player:
        opp_name = "yellow" if player.name == "pink" else "pink"
        return self.players[opp_name]

    def is_game_over(self) -> bool:
        return len(self.active_players()) <= 1

    def roll_dice(self) -> Tuple[int, int]:
        return (self.rng.randint(1, 6), self.rng.randint(1, 6))

    def _deck_for_card(self, card: Card) -> CyclicDeck:
        return self.surprise_deck if card.deck == DeckType.SURPRISE else self.treasure_deck

    def owns_complete_color_set(self, owner_name: str, prop_spec: PropertySpec) -> bool:
        if prop_spec.property_type != SpaceType.CITY:
            return False
        group_indices = GROUP_TO_INDICES[prop_spec.group]
        return all(self.properties[idx].owner == owner_name for idx in group_indices)

    def calculate_rent(
        self,
        space_index: int,
        dice_total: int,
        *,
        airport_multiplier: int = 1,
        force_company_10x: bool = False,
    ) -> int:
        """Calculate rent owed on a property at zero houses/hotels."""
        prop = self.properties[space_index]
        if prop.owner is None:
            return 0
        owner = self.players[prop.owner]
        if owner.bankrupt:
            return 0
        if self.config.no_rent_in_prison and owner.in_prison:
            return 0

        spec = prop.spec
        if spec.property_type == SpaceType.CITY:
            if self.owns_complete_color_set(prop.owner, spec):
                return spec.base_rent * 2
            return spec.base_rent

        if spec.property_type == SpaceType.AIRPORT:
            owned_airports = sum(
                1 for idx in AIRPORT_INDICES if self.properties[idx].owner == prop.owner
            )
            return AIRPORT_RENTS[owned_airports - 1] * airport_multiplier

        if spec.property_type == SpaceType.COMPANY:
            if force_company_10x:
                return 10 * dice_total
            owned_companies = sum(
                1 for idx in COMPANY_INDICES if self.properties[idx].owner == prop.owner
            )
            return COMPANY_MULTIPLIERS[owned_companies - 1] * dice_total

        return 0

    def charge_player(
        self,
        debtor: Player,
        amount: int,
        *,
        creditor: Optional[Player],
        to_vacation_pot: bool = False,
    ) -> bool:
        """
        Charge `debtor` `amount`.
        Returns True if debtor paid in full, or False if debtor went bankrupt.
        """
        if amount <= 0:
            return True

        if debtor.money >= amount:
            debtor.money -= amount
            if creditor is not None:
                creditor.money += amount
            elif to_vacation_pot and self.config.vacation_cash:
                self.vacation_pot += amount
            return True

        # Bankruptcy: debtor cannot meet the outstanding obligation.
        remaining_cash = max(0, debtor.money)
        debtor.money = 0
        debtor.bankrupt = True

        if creditor is not None:
            creditor.money += remaining_cash
            for prop in self.properties.values():
                if prop.owner == debtor.name:
                    prop.owner = creditor.name
            creditor.pardon_cards.extend(debtor.pardon_cards)
            debtor.pardon_cards.clear()
        else:
            if to_vacation_pot and self.config.vacation_cash:
                self.vacation_pot += remaining_cash
            for prop in self.properties.values():
                if prop.owner == debtor.name:
                    prop.owner = None
            for card in debtor.pardon_cards:
                self._deck_for_card(card).return_held_card(card)
            debtor.pardon_cards.clear()

        return False

    def move_forward(self, player: Player, steps: int) -> None:
        old_pos = player.position
        raw_pos = old_pos + steps
        new_pos = raw_pos % BOARD_SIZE
        player.position = new_pos

        if new_pos == START_INDEX:
            player.money += self.config.start_land_bonus
        elif raw_pos > BOARD_SIZE:
            player.money += self.config.start_pass_bonus

    def move_to_space(
        self,
        player: Player,
        target_index: int,
        *,
        collect_start: bool = True,
        from_card: bool = False,
    ) -> None:
        old_pos = player.position
        player.position = target_index
        if not collect_start:
            return
        if target_index == START_INDEX:
            if from_card and self.config.card_advance_to_start_bonus is not None:
                player.money += self.config.card_advance_to_start_bonus
            else:
                player.money += self.config.start_land_bonus
        elif target_index < old_pos:
            player.money += self.config.start_pass_bonus

    def move_relative(self, player: Player, steps: int) -> None:
        """Move forward or backward without awarding Start salary (used for 'Go back 3 steps')."""
        player.position = (player.position + steps) % BOARD_SIZE

    def send_to_prison(self, player: Player) -> None:
        player.position = PRISON_INDEX
        player.in_prison = True
        player.prison_attempts = 0

    def _find_next_space_of_type(self, current_pos: int, target_type: SpaceType) -> int:
        candidates = AIRPORT_INDICES if target_type == SpaceType.AIRPORT else COMPANY_INDICES
        for idx in candidates:
            if idx > current_pos:
                return idx
        return candidates[0]

    def run_auction(self, prop: PropertyState, starting_bidder: Player) -> Optional[Player]:
        """Run an English ascending auction among active players."""
        bidders = [starting_bidder]
        for other in self.active_players():
            if other is not starting_bidder:
                bidders.append(other)

        ceilings: Dict[str, int] = {
            p.name: min(p.money, p.policy.max_auction_bid(p, prop.spec, self)) for p in bidders
        }
        active_bidders: List[Player] = [
            p for p in bidders if ceilings[p.name] >= self.config.auction_start_bid
        ]
        if not active_bidders:
            return None

        current_bid = 0
        highest_bidder: Optional[Player] = None

        while active_bidders:
            bid_placed_in_round = False
            next_round_bidders: List[Player] = []

            for bidder in active_bidders:
                if bidder is highest_bidder:
                    next_round_bidders.append(bidder)
                    continue

                required_bid = (
                    self.config.auction_start_bid
                    if highest_bidder is None
                    else current_bid + self.config.auction_bid_increment
                )
                if required_bid <= ceilings[bidder.name] and required_bid <= bidder.money:
                    current_bid = required_bid
                    highest_bidder = bidder
                    bid_placed_in_round = True
                    next_round_bidders.append(bidder)

            active_bidders = next_round_bidders
            if len(active_bidders) <= 1 or not bid_placed_in_round:
                break

        if highest_bidder is not None:
            highest_bidder.money -= current_bid
            prop.owner = highest_bidder.name
        return highest_bidder

    def handle_unowned_property(self, player: Player, prop: PropertyState) -> None:
        if player.money >= prop.spec.price and player.policy.should_buy(player, prop.spec, self):
            player.money -= prop.spec.price
            prop.owner = player.name
            return

        if self.config.auctions_enabled:
            self.run_auction(prop, starting_bidder=player)

    def resolve_card(self, player: Player, card: Card, dice_total: int) -> None:
        eff = card.effect
        if eff == CardEffect.COLLECT_BANK:
            player.money += card.amount
        elif eff == CardEffect.PAY_BANK:
            self.charge_player(player, card.amount, creditor=None, to_vacation_pot=True)
        elif eff == CardEffect.COLLECT_FROM_EACH_PLAYER:
            for other in list(self.active_players()):
                if other is player:
                    continue
                self.charge_player(other, card.amount, creditor=player, to_vacation_pot=False)
                if self.is_game_over():
                    break
        elif eff == CardEffect.PAY_EACH_PLAYER:
            for other in list(self.active_players()):
                if other is player:
                    continue
                if not self.charge_player(player, card.amount, creditor=other, to_vacation_pot=False):
                    break
        elif eff == CardEffect.MOVE_TO_SPACE:
            assert card.target_index is not None
            self.move_to_space(player, card.target_index, collect_start=True, from_card=True)
            self.resolve_space(player, dice_total)
        elif eff == CardEffect.MOVE_TO_NEXT_TYPE:
            assert card.target_type is not None
            target_idx = self._find_next_space_of_type(player.position, card.target_type)
            self.move_to_space(player, target_idx, collect_start=True, from_card=True)
            if card.target_type == SpaceType.AIRPORT:
                mult = 2 if self.config.surprise_airport_double_rent else 1
                self.resolve_space(player, dice_total, airport_multiplier=mult)
            elif card.target_type == SpaceType.COMPANY:
                if self.config.surprise_company_reroll_10x:
                    d1, d2 = self.roll_dice()
                    self.resolve_space(player, d1 + d2, force_company_10x=True)
                else:
                    self.resolve_space(player, dice_total)
        elif eff == CardEffect.MOVE_RELATIVE:
            self.move_relative(player, card.steps)
            self.resolve_space(player, dice_total)
        elif eff == CardEffect.GO_TO_PRISON:
            self.send_to_prison(player)
        elif eff == CardEffect.PARDON:
            player.pardon_cards.append(card)
        elif eff == CardEffect.REPAIRS:
            houses = sum(p.houses for p in self.properties.values() if p.owner == player.name)
            hotels = sum(p.hotels for p in self.properties.values() if p.owner == player.name)
            cost = houses * card.house_cost + hotels * card.hotel_cost
            self.charge_player(player, cost, creditor=None, to_vacation_pot=True)

    def resolve_space(
        self,
        player: Player,
        dice_total: int,
        *,
        airport_multiplier: int = 1,
        force_company_10x: bool = False,
    ) -> None:
        space = BOARD_SPACES[player.position]
        stype = space.space_type

        if stype in (SpaceType.START, SpaceType.PRISON):
            return

        if stype == SpaceType.VACATION:
            if self.config.vacation_cash and self.vacation_pot > 0:
                player.money += self.vacation_pot
                self.vacation_pot = 0
            if self.config.vacation_skips_turn:
                player.skip_next_turn = True
            return

        if stype == SpaceType.GO_TO_PRISON:
            self.send_to_prison(player)
            return

        if stype == SpaceType.INCOME_TAX:
            # 10% of current cash (integer floor).
            tax = player.money // 10
            self.charge_player(player, tax, creditor=None, to_vacation_pot=True)
            return

        if stype == SpaceType.LUXURY_TAX:
            assert space.tax_amount is not None
            self.charge_player(player, space.tax_amount, creditor=None, to_vacation_pot=True)
            return

        if stype == SpaceType.SURPRISE:
            card = self.surprise_deck.draw()
            self.resolve_card(player, card, dice_total)
            return

        if stype == SpaceType.TREASURE:
            card = self.treasure_deck.draw()
            self.resolve_card(player, card, dice_total)
            return

        if stype in (SpaceType.CITY, SpaceType.AIRPORT, SpaceType.COMPANY):
            prop = self.properties[space.index]
            if prop.owner is None:
                self.handle_unowned_property(player, prop)
            elif prop.owner != player.name:
                owner = self.players[prop.owner]
                rent = self.calculate_rent(
                    space.index,
                    dice_total,
                    airport_multiplier=airport_multiplier,
                    force_company_10x=force_company_10x,
                )
                self.charge_player(player, rent, creditor=owner, to_vacation_pot=False)

    def play_turn(self, player: Player) -> None:
        """Execute one full turn for `player`, including prison handling and doubles extra rolls."""
        if player.bankrupt or self.is_game_over():
            return

        if player.skip_next_turn:
            player.skip_next_turn = False
            return

        # Prison turn handling
        if player.in_prison:
            strategy = player.policy.prison_strategy
            if player.pardon_cards and strategy in ("pardon_then_roll", "pay_or_pardon_immediately"):
                pardon = player.pardon_cards.pop(0)
                self._deck_for_card(pardon).return_held_card(pardon)
                player.in_prison = False
                player.prison_attempts = 0
                # Falls through to normal turn (doubles after exiting via card grant extra rolls).
            elif (
                strategy == "pay_or_pardon_immediately"
                and player.money >= self.config.prison_bail
            ):
                self.charge_player(
                    player, self.config.prison_bail, creditor=None, to_vacation_pot=True
                )
                player.in_prison = False
                player.prison_attempts = 0
                # Falls through to normal turn.
            else:
                d1, d2 = self.roll_dice()
                dice_total = d1 + d2
                player.prison_attempts += 1

                if d1 == d2:
                    # Escaped by rolling doubles: move, resolve, and DO NOT grant an extra roll.
                    player.in_prison = False
                    player.prison_attempts = 0
                    self.move_forward(player, dice_total)
                    self.resolve_space(player, dice_total)
                    return

                if player.prison_attempts >= 3:
                    # Third failed attempt: mandatory $50 bail, then move by the roll.
                    survived = self.charge_player(
                        player, self.config.prison_bail, creditor=None, to_vacation_pot=True
                    )
                    if not survived:
                        return
                    player.in_prison = False
                    player.prison_attempts = 0
                    self.move_forward(player, dice_total)
                    self.resolve_space(player, dice_total)
                return

        # Normal turn with doubles / three-doubles-to-prison
        consecutive_doubles = 0
        while True:
            d1, d2 = self.roll_dice()
            is_double = d1 == d2
            if is_double:
                consecutive_doubles += 1
                if consecutive_doubles == 3:
                    self.send_to_prison(player)
                    break

            self.move_forward(player, d1 + d2)
            self.resolve_space(player, d1 + d2)

            if (
                self.is_game_over()
                or player.bankrupt
                or player.in_prison
                or player.skip_next_turn
            ):
                break

            if not is_double:
                break

    def run(self) -> GameResult:
        """Simulate alternating turns until bankruptcy or `max_turns` is reached."""
        turn_idx = 0
        while not self.is_game_over() and self.turns_played < self.config.max_turns:
            current_player = self.players[self.turn_order[turn_idx % 2]]
            self.play_turn(current_player)
            self.turns_played += 1
            turn_idx += 1

        remaining = self.active_players()
        if len(remaining) == 1:
            winner: Optional[str] = remaining[0].name
            end_reason = "bankruptcy"
        else:
            winner = None
            end_reason = "max_turns"

        return GameResult(
            winner=winner,
            turns_played=self.turns_played,
            end_reason=end_reason,
            final_money={name: p.money for name, p in self.players.items()},
            final_positions={name: p.position for name, p in self.players.items()},
        )