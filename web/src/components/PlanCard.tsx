import type { PlanUpdated } from "../types";
import { RETAILER_LABELS, formatPounds } from "../types";

interface Props {
  plan: PlanUpdated | null;
}

export default function PlanCard({ plan }: Props) {
  return (
    <section className="panel">
      <h2>Trip plan</h2>
      {!plan || plan.plans.length === 0 ? (
        <p className="empty">
          Ask "where should I shop?" once your basket has a few items.
        </p>
      ) : (
        <ol className="plans">
          {plan.plans.map((p, i) => {
            const recommended = i === plan.recommended_index;
            return (
              <li
                key={p.stores.join("+")}
                className={recommended ? "plan recommended" : "plan"}
              >
                <div className="plan-header">
                  <span className="plan-stores">
                    {p.stores.map((s) => RETAILER_LABELS[s]).join(" + ")}
                  </span>
                  {recommended && <span className="badge">Recommended</span>}
                </div>
                <div className="plan-figures">
                  <span>
                    Basket <strong>{formatPounds(p.basket_total)}</strong>
                  </span>
                  <span>
                    Travel <strong>{p.travel_minutes} min</strong>
                  </span>
                  <span>
                    Effective <strong>{formatPounds(p.effective_cost)}</strong>
                  </span>
                </div>
                {p.missing.length > 0 && (
                  <p className="muted">Missing: {p.missing.join(", ")}</p>
                )}
                {recommended && plan.rationale && (
                  <p className="rationale">{plan.rationale}</p>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
