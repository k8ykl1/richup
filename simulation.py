"""simulation.py — Monte Carlo win-probability estimator for 2-player Richup.io."""

from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Dict, Optional

from board import BOARD_SIZE, build_fixed_ownership_map
from engine import GameConfig, PlayerPolicy, RichupGame, _validate_int


@dataclass(frozen=True)
class SimulationResult:
    simulations: int
    yellow_wins: int
    pink_wins: int
    draws: int
    yellow_win_pct: float
    pink_win_pct: float
    draw_pct: float
    average_turns: float
    seed: Optional[int]
    config: GameConfig

    def format_report(self) -> str:
        return (
            f"Richup.io Monte Carlo Results ({self.simulations:,} simulations, seed={self.seed})\n"
            f"  Yellow wins : {self.yellow_wins:>7,} ({self.yellow_win_pct:6.2f}%)\n"
            f"  Pink wins   : {self.pink_wins:>7,} ({self.pink_win_pct:6.2f}%)\n"
            f"  Draws       : {self.draws:>7,} ({self.draw_pct:6.2f}%)\n"
            f"  Avg turns   : {self.average_turns:7.2f} "
            f"(max_turns={self.config.max_turns}, "
            f"auctions={self.config.auctions_enabled}, "
            f"vacation_cash={self.config.vacation_cash})"
        )


def simulate_matchup(
    pink_money: int,
    yellow_money: int,
    pink_position: int,
    yellow_position: int,
    *,
    simulations: int = 10_000,
    max_turns: int = 500,
    auctions_enabled: bool = False,
    vacation_cash: bool = False,
    seed: Optional[int] = None,
    config: Optional[GameConfig] = None,
    ownership_map: Optional[Dict[int, str]] = None,
    pink_policy: Optional[PlayerPolicy] = None,
    yellow_policy: Optional[PlayerPolicy] = None,
    pink_in_prison: bool = False,
    yellow_in_prison: bool = False,
) -> SimulationResult:
    """Run `simulations` independent games from identical starting state and return full stats."""
    _validate_int(pink_money, "pink_money", 0)
    _validate_int(yellow_money, "yellow_money", 0)
    _validate_int(pink_position, "pink_position", 0, BOARD_SIZE - 1)
    _validate_int(yellow_position, "yellow_position", 0, BOARD_SIZE - 1)
    _validate_int(simulations, "simulations", 1)
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise TypeError("seed must be an int or None.")

    effective_config = (
        config
        if config is not None
        else GameConfig(
            max_turns=max_turns,
            auctions_enabled=auctions_enabled,
            vacation_cash=vacation_cash,
        )
    )
    effective_config.validate()

    base_ownership = build_fixed_ownership_map() if ownership_map is None else dict(ownership_map)
    master_rng = random.Random(seed)

    yellow_wins = 0
    pink_wins = 0
    draws = 0
    total_turns = 0

    for _ in range(simulations):
        # Independent per-game RNG derived from master_rng for reproducible Monte Carlo runs.
        game_rng = random.Random(master_rng.getrandbits(64))
        game = RichupGame(
            pink_money=pink_money,
            yellow_money=yellow_money,
            pink_position=pink_position,
            yellow_position=yellow_position,
            config=effective_config,
            rng=game_rng,
            ownership_map=base_ownership,
            pink_policy=pink_policy,
            yellow_policy=yellow_policy,
            pink_in_prison=pink_in_prison,
            yellow_in_prison=yellow_in_prison,
        )
        outcome = game.run()
        total_turns += outcome.turns_played

        if outcome.winner == "yellow":
            yellow_wins += 1
        elif outcome.winner == "pink":
            pink_wins += 1
        else:
            draws += 1

    return SimulationResult(
        simulations=simulations,
        yellow_wins=yellow_wins,
        pink_wins=pink_wins,
        draws=draws,
        yellow_win_pct=(yellow_wins / simulations) * 100.0,
        pink_win_pct=(pink_wins / simulations) * 100.0,
        draw_pct=(draws / simulations) * 100.0,
        average_turns=total_turns / simulations,
        seed=seed,
        config=effective_config,
    )


def predict_yellow_win(
    pink_money: int,
    yellow_money: int,
    pink_position: int,
    yellow_position: int,
    *,
    simulations: int = 10_000,
    max_turns: int = 500,
    auctions_enabled: bool = False,
    vacation_cash: bool = False,
    seed: Optional[int] = None,
    starting_player: str = "pink",
    verbose: bool = True,
) -> float:
    """
    Estimate Yellow's win percentage over at least 10,000 independent Richup.io games.
    Prints a summary report (Yellow %, Pink %, Draw %, counts) when `verbose=True`
    and returns Yellow's estimated win percentage as a float.
    """
    _validate_int(simulations, "simulations", 10_000)

    config = GameConfig(
        max_turns=max_turns,
        auctions_enabled=auctions_enabled,
        vacation_cash=vacation_cash,
        starting_player=starting_player,
    )
    result = simulate_matchup(
        pink_money=pink_money,
        yellow_money=yellow_money,
        pink_position=pink_position,
        yellow_position=yellow_position,
        simulations=simulations,
        seed=seed,
        config=config,
    )
    if verbose:
        print(result.format_report())
    return result.yellow_win_pct


if __name__ == "__main__":
    # Runnable example: Pink has $600 at Berlin (19), Yellow has $650 at Venice (11).
    yellow_pct = predict_yellow_win(
        pink_money=600,
        yellow_money=650,
        pink_position=19,
        yellow_position=11,
        simulations=10_000,
        max_turns=500,
        auctions_enabled=False,
        vacation_cash=False,
        seed=42,
    )
    print(f"\nReturned Yellow win probability: {yellow_pct:.2f}%")