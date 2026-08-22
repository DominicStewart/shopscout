export type Retailer =
  | "tesco"
  | "sainsburys"
  | "asda"
  | "morrisons"
  | "waitrose"
  | "aldi";

/** Fixed column order used everywhere in the UI. */
export const RETAILERS: Retailer[] = [
  "tesco",
  "sainsburys",
  "asda",
  "morrisons",
  "waitrose",
  "aldi",
];

export const RETAILER_LABELS: Record<Retailer, string> = {
  tesco: "Tesco",
  sainsburys: "Sainsbury's",
  asda: "Asda",
  morrisons: "Morrisons",
  waitrose: "Waitrose",
  aldi: "Aldi",
};

export interface BasketItem {
  query: string;
  product_name: string;
  prices: Partial<Record<Retailer, number>>;
}

export interface BasketUpdated {
  type: "basket_updated";
  items: BasketItem[];
  totals: Partial<Record<Retailer, number | null>>;
  unmatched: string[];
  time_value_per_hour?: number;
}

export interface TripPlan {
  stores: Retailer[];
  basket_total: number;
  travel_minutes: number;
  effective_cost: number;
  assignments: Record<string, Retailer>;
  missing: string[];
}

export interface PlanUpdated {
  type: "plan_updated";
  plans: TripPlan[];
  recommended_index: number;
  time_value_per_hour?: number;
  rationale?: string;
}

export type ServerMessage = BasketUpdated | PlanUpdated;

export function formatPounds(value: number): string {
  return `£${value.toFixed(2)}`;
}

export function cheapestPrice(
  values: Partial<Record<Retailer, number | null>>,
): number | null {
  const prices = RETAILERS.map((r) => values[r]).filter(
    (p): p is number => p != null,
  );
  return prices.length ? Math.min(...prices) : null;
}
