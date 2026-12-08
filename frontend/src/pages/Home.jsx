import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api";
import { StockChart, TrendChart } from "../components/Charts";
import { Banner, OverviewSkeleton, PageHeader } from "../components/Ui";
import { formatDateTime, money, qty, stockTone } from "../format";

const periods = [
  { id: "today", label: "Today" },
  { id: "week", label: "Weekly" },
  { id: "month", label: "Monthly" },
  { id: "all", label: "Till date" },
];

export default function Home() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [period, setPeriod] = useState("today");

  useEffect(() => {
    let live = true;
    api("/dashboard/")
      .then((payload) => {
        if (live) setData(payload);
      })
      .catch((err) => {
        if (live) setError(errorText(err));
      });
    return () => {
      live = false;
    };
  }, []);

  return (
    <div className="page">
      <PageHeader
        title="Overview"
        actions={
          <>
            <Link className="btn ghost" to="/purchases/new">New purchase</Link>
            <Link className="btn" to="/sales/new">New sale</Link>
          </>
        }
      />
      <Banner>{error}</Banner>
      {!data && !error && <OverviewSkeleton />}
      {data && (
        <>
          <div className="seg period-seg" role="tablist">
            {periods.map((item) => (
              <button
                key={item.id}
                type="button"
                className={item.id === period ? "active" : ""}
                onClick={() => setPeriod(item.id)}
              >
                {item.label}
              </button>
            ))}
          </div>
          <section className="stats">
            <article className="stat">
              <span>Stock at sale rate</span>
              <strong>{money(data.stock_value)}</strong>
            </article>
            <article className="stat">
              <span>Sales</span>
              <strong>{money(data.periods[period].sales)}</strong>
            </article>
            <article className="stat">
              <span>Purchases</span>
              <strong>{money(data.periods[period].purchases)}</strong>
            </article>
            <article className="stat">
              <span>Profit</span>
              <strong className={Number(data.periods[period].profit) < 0 ? "down" : ""}>
                {money(data.periods[period].profit)}
              </strong>
            </article>
            <article className="stat">
              <span>Out of stock</span>
              <strong>{data.low_stock}</strong>
            </article>
          </section>
          <section className="charts">
            <article className="card chart-card">
              <div className="chart-head">
                <h2>Sales and purchases</h2>
                <div className="legend">
                  <span><i className="swatch sales" /> Sales</span>
                  <span><i className="swatch purchases" /> Purchases</span>
                </div>
              </div>
              <TrendChart rows={data.trend || []} />
            </article>
            <article className="card chart-card">
              <h2>Stock value</h2>
              <StockChart rows={data.stock_bars || []} />
            </article>
          </section>
          <section className="split">
            <article className="card">
              <h2>Out of stock</h2>
              <ul className="plain">
                {data.low_products.map((product) => (
                  <li key={product.id}>
                    <div>
                      <strong>{product.name}</strong>
                      <p>{[product.brand, product.size, product.sku].filter(Boolean).join(" · ")}</p>
                    </div>
                    <span className={`tag ${stockTone(product)}`}>
                      {qty(product.quantity_on_hand)} {product.unit}
                    </span>
                  </li>
                ))}
              </ul>
            </article>
            <article className="card">
              <h2>Latest movements</h2>
              <ul className="feed">
                {data.recent_movements.map((row) => (
                  <li key={row.id}>
                    <span className={`dir ${row.direction}`}>{row.direction === "in" ? "In" : "Out"}</span>
                    <div>
                      <strong>{row.product_name}</strong>
                      <p>
                        {row.note || row.source_type}
                        {row.invoice_number && (
                          <>
                            {" · "}
                            <Link to={`/${row.invoice_kind === "sale" ? "sales" : "purchases"}/${row.invoice_id}`}>
                              {row.invoice_number}
                            </Link>
                          </>
                        )}
                      </p>
                    </div>
                    <div className="feed-num">
                      <b>
                        {row.direction === "in" ? "+" : "−"}
                        {qty(row.quantity)} {row.product_unit}
                      </b>
                      <small>{formatDateTime(row.occurred_at)}</small>
                    </div>
                  </li>
                ))}
              </ul>
            </article>
          </section>
        </>
      )}
    </div>
  );
}
