import type { BasketUpdated, PlanUpdated } from "./types";

export const DEMO_MODE = new URLSearchParams(window.location.search).has("demo");

export const DEMO_BASKET: BasketUpdated = {
  type: "basket_updated",
  items: [
    { query: "lasagne sheets", product_name: "lasagne sheets", prices: { tesco: 1.10, sainsburys: 1.15, asda: 0.98, morrisons: 1.05, waitrose: 1.60, aldi: 0.89 } },
    { query: "beef mince", product_name: "beef mince 500g", prices: { tesco: 3.49, sainsburys: 3.65, asda: 3.28, morrisons: 3.39, waitrose: 4.50, aldi: 2.99 } },
    { query: "chopped tomatoes", product_name: "chopped tomatoes", prices: { tesco: 0.52, sainsburys: 0.55, asda: 0.47, morrisons: 0.49, waitrose: 0.85, aldi: 0.41 } },
    { query: "cheddar", product_name: "cheddar 400g", prices: { tesco: 2.85, sainsburys: 3.00, asda: 2.68, morrisons: 2.75, waitrose: 3.90, aldi: 2.49 } },
    { query: "mozzarella", product_name: "mozzarella", prices: { tesco: 0.95, sainsburys: 1.00, asda: 0.87, morrisons: 0.90, waitrose: 1.40, aldi: 0.75 } },
    { query: "onions", product_name: "onions 1kg", prices: { tesco: 0.95, sainsburys: 1.00, asda: 0.89, morrisons: 0.92, waitrose: 1.30, aldi: 0.79 } },
  ],
  totals: { tesco: 9.86, sainsburys: 10.35, asda: 9.17, morrisons: 9.50, waitrose: 13.55, aldi: 8.32 },
  unmatched: ["oat milk"],
};

export const DEMO_PLAN: PlanUpdated = {
  type: "plan_updated",
  plans: [
    {
      stores: ["tesco"],
      basket_total: 9.86,
      travel_minutes: 8,
      effective_cost: 11.46,
      assignments: {
        "lasagne sheets": "tesco", "beef mince 500g": "tesco", "chopped tomatoes": "tesco",
        "cheddar 400g": "tesco", "mozzarella": "tesco", "onions 1kg": "tesco",
      },
      missing: [],
    },
    {
      stores: ["aldi"],
      basket_total: 8.32,
      travel_minutes: 22,
      effective_cost: 12.72,
      assignments: {
        "lasagne sheets": "aldi", "beef mince 500g": "aldi", "chopped tomatoes": "aldi",
        "cheddar 400g": "aldi", "mozzarella": "aldi", "onions 1kg": "aldi",
      },
      missing: [],
    },
    {
      stores: ["tesco", "aldi"],
      basket_total: 8.32,
      travel_minutes: 30,
      effective_cost: 14.32,
      assignments: {
        "lasagne sheets": "aldi", "beef mince 500g": "aldi", "chopped tomatoes": "aldi",
        "cheddar 400g": "aldi", "mozzarella": "aldi", "onions 1kg": "aldi",
      },
      missing: [],
    },
  ],
  recommended_index: 0,
  time_value_per_hour: 12,
};
