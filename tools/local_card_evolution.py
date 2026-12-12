"""Plan a local Pro Shot from the pinned card and experience rules."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

PRO_SHOT = 3
_MAX_EVOLUTION = 3
_RECIPE_SLOTS = 5


class CardEvolutionError(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class _EvolutionStep:
    minimum_experience: int
    materials: tuple[tuple[int, int], ...]


class CardEvolution:
    def __init__(self, fixture: dict):
        thresholds = {int(rarity): dict(levels) for rarity, levels in fixture["enhance_thresholds"].items()}
        common_ids = {item_id for item_id, _ in fixture["common_items"]}
        self._steps: dict[int, tuple[_EvolutionStep, ...]] = {}
        for costume_id, costume in fixture["enhance_costumes"].items():
            experience_at_level = thresholds[costume["rarity"]]
            cap = costume["max_level"]
            max_evolution = min(_MAX_EVOLUTION, costume["max_evo_level"])
            steps = []
            for next_evolution in range(1, max_evolution + 1):
                slots = [costume[f"need_evo{next_evolution}_item_{slot}"] for slot in range(1, _RECIPE_SLOTS + 1)]
                if any(type(item_id) is not int or (item_id and item_id not in common_ids) for item_id in slots):
                    raise ValueError("Invalid evolution material.")
                materials = Counter(item_id for item_id in slots if item_id)
                steps.append(_EvolutionStep(experience_at_level[cap], tuple(materials.items())))
                cap += costume[f"max_level_{next_evolution}"]
            self._steps[int(costume_id)] = tuple(steps)

    def plan(self, card: Mapping[str, object], balances: Mapping[int, int]) -> tuple[int, dict[int, int]]:
        """Return the next evolution and new balances for the debited items."""
        costume_id = card.get("costume_id")
        if type(costume_id) is not int or costume_id not in self._steps:
            raise CardEvolutionError("unknown_evolution_costume")
        evolution = card.get("evolution")
        if type(evolution) is not int or evolution < 0:
            raise CardEvolutionError("invalid_card_evolution")

        steps = self._steps[costume_id]
        if evolution >= len(steps):
            raise CardEvolutionError("card_cannot_evolve_further")
        step = steps[evolution]
        experience = card.get("experience")
        if type(experience) is not int or experience < step.minimum_experience:
            raise CardEvolutionError("card_must_reach_current_level_cap")

        remaining_items = {}
        for item_id, count in step.materials:
            balance = balances.get(item_id, 0)
            if type(balance) is not int or balance < count:
                raise CardEvolutionError("insufficient_evolution_materials")
            remaining_items[item_id] = balance - count
        return evolution + 1, remaining_items
