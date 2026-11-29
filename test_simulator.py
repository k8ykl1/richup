"""test_simulator.py — Unit tests for rent, movement, cards, prison, bankruptcy, auctions, and reproducibility."""

from __future__ import annotations

import random
import unittest
from typing import List, Tuple

from board import (
    BOARD_SPACES,
    PRISON_INDEX,
    PROPERTIES_BY_NAME,
    START_INDEX,
    VACATION_INDEX,
    build_fixed_ownership_map,
)
from cards import DEFAULT_SURPRISE_CARDS, DEFAULT_TREASURE_CARDS, CardEffect, CyclicDeck, DeckType
from engine import GameConfig, PlayerPolicy, RichupGame
from simulation import predict_yellow_win, simulate_matchup


class ScriptedRichupGame(RichupGame):
    """Test helper that injects deterministic dice rolls."""

    def __init__(self, rolls: List[Tuple[int, int]], *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._rolls = list(rolls)

    def roll_dice(self) -> Tuple[int, int]:
        if not self._rolls:
            raise AssertionError("Scripted dice roll queue exhausted.")
        return self._rolls.pop(0)


class TestRichupSimulator(unittest.TestCase):
    def test_board_and_fixed_ownership(self) -> None:
        self.assertEqual(len(BOARD_SPACES), 40)
        ownership = build_fixed_ownership_map()
        self.assertEqual(len(ownership), 28)
        self.assertEqual(sum(1 for owner in ownership.values() if owner == "pink"), 15)
        self.assertEqual(sum(1 for owner in ownership.values() if owner == "yellow"), 13)
        self.assertEqual(BOARD_SPACES[5].name, "TLV Airport")
        self.assertEqual(BOARD_SPACES[12].name, "Electric Company")
        self.assertEqual(BOARD_SPACES[28].name, "Water Company")
        self.assertEqual(BOARD_SPACES[39].name, "New York")

    def test_rent_calculations(self) -> None:
        # Base fixed ownership: split colour sets, Pink has 2 companies + 1 airport, Yellow has 3 airports.
        game = RichupGame(1000, 1000, 0, 0, rng=random.Random(1))

        # Single-city rent (no complete set)
        self.assertEqual(game.calculate_rent(PROPERTIES_BY_NAME["Salvador"].space_index, 7), 2)
        self.assertEqual(game.calculate_rent(PROPERTIES_BY_NAME["New York"].space_index, 7), 50)

        # Complete colour-set doubling (give Rio to Pink so Pink owns all of Brazil)
        rio_idx = PROPERTIES_BY_NAME["Rio"].space_index
        game.properties[rio_idx].owner = "pink"
        self.assertEqual(game.calculate_rent(PROPERTIES_BY_NAME["Salvador"].space_index, 7), 4)
        self.assertEqual(game.calculate_rent(rio_idx, 7), 8)

        # Airport rents: Yellow has 3 -> $100, Pink has 1 -> $25; give 4th to Yellow -> $200
        self.assertEqual(game.calculate_rent(PROPERTIES_BY_NAME["TLV Airport"].space_index, 7), 100)
        self.assertEqual(game.calculate_rent(PROPERTIES_BY_NAME["JFK Airport"].space_index, 7), 25)
        game.properties[PROPERTIES_BY_NAME["JFK Airport"].space_index].owner = "yellow"
        self.assertEqual(game.calculate_rent(PROPERTIES_BY_NAME["TLV Airport"].space_index, 7), 200)

        # Company rents: Pink has 2 -> 10x dice; split to 1 -> 4x dice
        elec_idx = PROPERTIES_BY_NAME["Electric Company"].space_index
        water_idx = PROPERTIES_BY_NAME["Water Company"].space_index
        self.assertEqual(game.calculate_rent(elec_idx, 8), 80)
        game.properties[water_idx].owner = "yellow"
        self.assertEqual(game.calculate_rent(elec_idx, 8), 32)
        self.assertEqual(game.calculate_rent(water_idx, 8), 32)

    def test_movement_start_taxes_and_vacation_cash(self) -> None:
        cfg = GameConfig(vacation_cash=True, start_pass_bonus=200, start_land_bonus=300)
        # Pink at 38 rolls (1, 1) -> lands on Start (0) -> +$300, extra roll (1, 3) -> lands on Income Tax (4)
        game = ScriptedRichupGame([(1, 1), (1, 3)], 500, 500, 38, 17, config=cfg)
        game.play_turn(game.players["pink"])
        # 500 + 300 = 800, Income Tax = 10% of 800 = 80 -> 720; vacation_pot = 80
        self.assertEqual(game.players["pink"].position, 4)
        self.assertEqual(game.players["pink"].money, 720)
        self.assertEqual(game.vacation_pot, 80)

        # Yellow at 17 rolls (1, 2) -> lands on Vacation (20) -> collects $80 pot
        game2 = ScriptedRichupGame([(1, 2)], 500, 500, 0, 17, config=cfg)
        game2.vacation_pot = 80
        game2.play_turn(game2.players["yellow"])
        self.assertEqual(game2.players["yellow"].position, VACATION_INDEX)
        self.assertEqual(game2.players["yellow"].money, 580)
        self.assertEqual(game2.vacation_pot, 0)

        # Passing Start (38 + 5 -> 3 Rio, owned by Yellow, rent $4)
        game3 = ScriptedRichupGame([(2, 3)], 500, 500, 38, 0, config=cfg)
        game3.play_turn(game3.players["pink"])
        self.assertEqual(game3.players["pink"].position, 3)
        self.assertEqual(game3.players["pink"].money, 500 + 200 - 4)

    def test_three_consecutive_doubles_sends_to_prison(self) -> None:
        # Three doubles in a row from 0: moves to 2 (if safe), Wait: start at 10 to avoid cards!
        # 10 + 4 = 14 (Rome, Yellow $12), 14 + 4 = 18 (Munich, Pink), 3rd double (2, 2) -> Prison without moving
        game = ScriptedRichupGame([(2, 2), (2, 2), (2, 2)], 500, 500, 10, 0)
        game.play_turn(game.players["pink"])
        self.assertTrue(game.players["pink"].in_prison)
        self.assertEqual(game.players["pink"].position, PRISON_INDEX)

    def test_cyclic_card_deck_and_pardon_retention(self) -> None:
        rng = random.Random(123)
        deck = CyclicDeck(DeckType.SURPRISE, DEFAULT_SURPRISE_CARDS, rng)

        first_cycle = [deck.draw() for _ in range(len(DEFAULT_SURPRISE_CARDS))]
        self.assertEqual(len({c.card_id for c in first_cycle}), len(DEFAULT_SURPRISE_CARDS))

        pardon_cards = [c for c in first_cycle if c.effect == CardEffect.PARDON]
        self.assertEqual(len(pardon_cards), 1)
        self.assertEqual(deck.held_count, 1)

        # Next cycle must only contain the remaining 16 non-held cards.
        second_cycle = [deck.draw() for _ in range(len(DEFAULT_SURPRISE_CARDS) - 1)]
        self.assertEqual(len({c.card_id for c in second_cycle}), len(DEFAULT_SURPRISE_CARDS) - 1)
        self.assertNotIn(pardon_cards[0].card_id, {c.card_id for c in second_cycle})

        # Return Pardon card; it must reappear in the following cycle.
        deck.return_held_card(pardon_cards[0])
        self.assertEqual(deck.held_count, 0)
        third_cycle = [deck.draw() for _ in range(len(DEFAULT_SURPRISE_CARDS))]
        self.assertIn(pardon_cards[0].card_id, {c.card_id for c in third_cycle})

        # Verify Treasure deck also cycles without premature repeats.
        t_deck = CyclicDeck(DeckType.TREASURE, DEFAULT_TREASURE_CARDS, rng)
        t_cycle = [t_deck.draw() for _ in range(len(DEFAULT_TREASURE_CARDS))]
        self.assertEqual(len({c.card_id for c in t_cycle}), len(DEFAULT_TREASURE_CARDS))

    def test_prison_escape_doubles_no_extra_roll(self) -> None:
        # Escapes on attempt 1 with (3, 3) -> moves to 16 (Frankfurt, Yellow $14); MUST NOT consume 2nd roll.
        game = ScriptedRichupGame([(3, 3), (1, 2)], 500, 500, PRISON_INDEX, 0, pink_in_prison=True)
        game.play_turn(game.players["pink"])
        self.assertFalse(game.players["pink"].in_prison)
        self.assertEqual(game.players["pink"].position, 16)
        self.assertEqual(len(game._rolls), 1)  # Second roll untouched.

    def test_prison_three_failed_attempts_then_bail_and_move(self) -> None:
        # Fails 3 attempts: (1, 2), (2, 3), (1, 4). On 3rd, pays $50 bail and moves 5 spaces to MUC Airport (15, Yellow $100).
        game = ScriptedRichupGame(
            [(1, 2), (2, 3), (1, 4)],
            500,
            500,
            PRISON_INDEX,
            0,
            pink_in_prison=True,
        )
        pink = game.players["pink"]
        game.play_turn(pink)
        self.assertTrue(pink.in_prison)
        self.assertEqual(pink.prison_attempts, 1)

        game.play_turn(pink)
        self.assertTrue(pink.in_prison)
        self.assertEqual(pink.prison_attempts, 2)

        game.play_turn(pink)
        self.assertFalse(pink.in_prison)
        self.assertEqual(pink.prison_attempts, 0)
        self.assertEqual(pink.position, 15)
        self.assertEqual(pink.money, 500 - 50 - 100)

    def test_bankruptcy_transfers_assets_to_creditor(self) -> None:
        # Pink has $10 at index 34 (London), rolls (2, 3) -> lands on New York (39)? No, Pink owns NY!
        # Put Yellow at index 34 with $10, rolls (2, 3) -> lands on New York (39, Pink $50) -> bankrupt!
        game = ScriptedRichupGame([(2, 3)], 100, 10, 0, 34)
        yellow = game.players["yellow"]
        pink = game.players["pink"]
        pardon = game.surprise_deck.draw()
        while pardon.effect != CardEffect.PARDON:
            pardon = game.surprise_deck.draw()
        yellow.pardon_cards.append(pardon)

        game.play_turn(yellow)
        self.assertTrue(yellow.bankrupt)
        self.assertEqual(yellow.money, 0)
        self.assertEqual(pink.money, 110)
        self.assertEqual(len(pink.pardon_cards), 1)
        self.assertTrue(all(prop.owner == "pink" for prop in game.properties.values()))
        self.assertTrue(game.is_game_over())

    def test_auction_behavior(self) -> None:
        # Empty ownership map so Salvador (index 1, price $60) is unowned.
        # Pink declines (reserve $500 > remaining cash $100 - $60), but bids up to $40 in auction.
        # Yellow bids up to $60 in auction and wins at $41.
        pink_policy = PlayerPolicy(
            buy_cash_reserve=500, auction_cash_reserve=0, auction_max_price_ratio=40 / 60
        )
        yellow_policy = PlayerPolicy(
            buy_cash_reserve=500, auction_cash_reserve=0, auction_max_price_ratio=1.0
        )

        # Auctions disabled: property remains unowned.
        game_no_auc = ScriptedRichupGame(
            [(1, 2)],
            100,
            100,
            0,
            0,
            config=GameConfig(auctions_enabled=False),
            ownership_map={},
            pink_policy=pink_policy,
            yellow_policy=yellow_policy,
        )
        # Index 3 is Rio ($60)
        game_no_auc.play_turn(game_no_auc.players["pink"])
        self.assertIsNone(game_no_auc.properties[3].owner)

        # Auctions enabled: Yellow outbids Pink's $40 cap and wins at $41.
        game_auc = ScriptedRichupGame(
            [(1, 2)],
            100,
            100,
            0,
            0,
            config=GameConfig(auctions_enabled=True, auction_start_bid=2, auction_bid_increment=1),
            ownership_map={},
            pink_policy=pink_policy,
            yellow_policy=yellow_policy,
        )
        game_auc.play_turn(game_auc.players["pink"])
        self.assertEqual(game_auc.properties[3].owner, "yellow")
        self.assertEqual(game_auc.players["yellow"].money, 100 - 41)

    def test_reproducibility_and_input_validation(self) -> None:
        r1 = simulate_matchup(500, 500, 0, 0, simulations=200, max_turns=250, seed=999)
        r2 = simulate_matchup(500, 500, 0, 0, simulations=200, max_turns=250, seed=999)
        self.assertEqual(r1, r2)

        with self.assertRaises(ValueError):
            predict_yellow_win(500, 500, 0, 0, simulations=9_999, verbose=False)
        with self.assertRaises(ValueError):
            simulate_matchup(-1, 500, 0, 0, simulations=10)
        with self.assertRaises(ValueError):
            simulate_matchup(500, 500, 40, 0, simulations=10)
        with self.assertRaises(TypeError):
            simulate_matchup(True, 500, 0, 0, simulations=10)


if __name__ == "__main__":
    unittest.main()