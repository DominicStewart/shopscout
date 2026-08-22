from dataclasses import dataclass
from itertools import combinations


@dataclass
class TripPlan:
    stores: list[str]
    basket_total: float
    travel_minutes: float
    effective_cost: float
    assignments: dict[str, str]
    missing: list[str]

def build_plans(prices, travel, time_value_per_hour=12.0, max_stores=2, top_n=4):
    retailers = [r for r in travel if any(r in p for p in prices.values())]
    combos = [c for k in range(1, max_stores + 1) for c in combinations(retailers, k)]
    max_price = max((v for p in prices.values() for v in p.values()), default=0.0)
    plans = []
    for combo in combos:
        total, assignments, missing = 0.0, {}, []
        for item, by_r in prices.items():
            options = {r: by_r[r] for r in combo if r in by_r}
            if not options:
                missing.append(item)
                total += max_price
                continue
            best = min(options, key=options.get)
            assignments[item] = best
            total += options[best]
        travel_minutes = sum(travel[r] for r in combo)
        effective = total + travel_minutes / 60.0 * time_value_per_hour
        plans.append(TripPlan(list(combo), round(total, 2), travel_minutes,
                              round(effective, 2), assignments, missing))
    plans.sort(key=lambda p: p.effective_cost)
    return plans[:top_n]
