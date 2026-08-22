import type { BasketUpdated } from "../types";
import { RETAILERS, RETAILER_LABELS, formatPounds } from "../types";

interface Props {
  basket: BasketUpdated | null;
}

export default function BasketMatrix({ basket }: Props) {
  return (
    <section className="panel">
      <h2>Basket</h2>
      {!basket || basket.items.length === 0 ? (
        <p className="empty">
          No items yet. Say something like "add beef mince and milk", or hold
          your shopping list up to the camera.
        </p>
      ) : (
        <>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th className="item-col">Item</th>
                  {RETAILERS.map((r) => (
                    <th key={r}>{RETAILER_LABELS[r]}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {basket.items.map((item) => {
                  const prices = RETAILERS.map((r) => item.prices[r]).filter(
                    (p): p is number => p != null,
                  );
                  const cheapest = prices.length ? Math.min(...prices) : null;
                  return (
                    <tr key={item.query}>
                      <td className="item-col">{item.product_name}</td>
                      {RETAILERS.map((r) => {
                        const price = item.prices[r];
                        const highlight =
                          price != null && cheapest != null && price === cheapest;
                        return (
                          <td
                            key={r}
                            className={highlight ? "price cheapest" : "price"}
                          >
                            {price != null ? formatPounds(price) : "-"}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
              <tfoot>
                <tr>
                  <td className="item-col">Total</td>
                  {RETAILERS.map((r) => {
                    const total = basket.totals[r];
                    return (
                      <td key={r} className="price">
                        {total != null ? formatPounds(total) : "-"}
                      </td>
                    );
                  })}
                </tr>
              </tfoot>
            </table>
          </div>
          {basket.unmatched.length > 0 && (
            <p className="muted">Not matched: {basket.unmatched.join(", ")}</p>
          )}
        </>
      )}
    </section>
  );
}
