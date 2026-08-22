import type { BasketUpdated, Retailer } from "../types";
import { RETAILERS, RETAILER_LABELS, cheapestPrice, formatPounds } from "../types";

interface Props {
  basket: BasketUpdated | null;
}

function PriceCells({
  values,
}: {
  values: Partial<Record<Retailer, number | null>>;
}) {
  const cheapest = cheapestPrice(values);
  return (
    <>
      {RETAILERS.map((r) => {
        const price = values[r];
        const highlight = price != null && cheapest != null && price === cheapest;
        return (
          <td key={r} className={highlight ? "price cheapest" : "price"}>
            {price != null ? formatPounds(price) : "-"}
          </td>
        );
      })}
    </>
  );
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
                    <th key={r} className={`retailer retailer-${r}`}>
                      {RETAILER_LABELS[r]}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {basket.items.map((item) => (
                  <tr key={item.query}>
                    <td className="item-col">{item.product_name}</td>
                    <PriceCells values={item.prices} />
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <td className="item-col">Total</td>
                  <PriceCells values={basket.totals} />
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
