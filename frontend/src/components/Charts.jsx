import { useState } from "react";
import { money } from "../format";

function dayLabel(iso) {
  const date = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

function smooth(points) {
  if (points.length === 0) return "";
  let path = `M${points[0].x.toFixed(1)},${points[0].y.toFixed(1)}`;
  for (let index = 0; index < points.length - 1; index += 1) {
    const current = points[index];
    const next = points[index + 1];
    const mid = (current.x + next.x) / 2;
    path += ` C${mid.toFixed(1)},${current.y.toFixed(1)} ${mid.toFixed(1)},${next.y.toFixed(1)} ${next.x.toFixed(1)},${next.y.toFixed(1)}`;
  }
  return path;
}

function area(points, base) {
  if (points.length === 0) return "";
  const last = points[points.length - 1];
  const first = points[0];
  return `${smooth(points)} L${last.x.toFixed(1)},${base} L${first.x.toFixed(1)},${base} Z`;
}

export function TrendChart({ rows }) {
  const [active, setActive] = useState(null);
  const width = 640;
  const height = 168;
  const pad = { l: 4, r: 4, t: 12, b: 24 };
  const sales = rows.map((row) => Number(row.sales) || 0);
  const purchases = rows.map((row) => Number(row.purchases) || 0);
  const max = Math.max(1, ...sales, ...purchases);
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;
  const step = rows.length > 1 ? innerW / (rows.length - 1) : innerW;
  const point = (value, index) => ({
    x: pad.l + index * step,
    y: pad.t + (1 - value / max) * innerH,
  });
  const salePoints = sales.map(point);
  const purchasePoints = purchases.map(point);
  const base = height - pad.b;
  const current = active == null ? null : rows[active];

  return (
    <div className="chart-plot" onMouseLeave={() => setActive(null)}>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Sales and purchases for the last 14 days">
        <defs>
          <linearGradient id="sales-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#1a2420" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#1a2420" stopOpacity="0.02" />
          </linearGradient>
          <linearGradient id="purchase-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#2f7d9a" stopOpacity="0.24" />
            <stop offset="100%" stopColor="#2f7d9a" stopOpacity="0.02" />
          </linearGradient>
        </defs>
        {[0.25, 0.5, 0.75, 1].map((mark) => {
          const y = pad.t + (1 - mark) * innerH;
          return <line key={mark} x1={pad.l} x2={width - pad.r} y1={y} y2={y} className="chart-grid" />;
        })}
        <path d={area(purchasePoints, base)} fill="url(#purchase-fill)" />
        <path d={smooth(purchasePoints)} className="chart-line purchase" />
        <path d={area(salePoints, base)} fill="url(#sales-fill)" />
        <path d={smooth(salePoints)} className="chart-line sales" />
        {rows.map((row, index) => {
          const slot = rows.length > 1 ? innerW / rows.length : innerW;
          const x = pad.l + index * step - slot / 2;
          return (
            <rect
              key={row.date}
              x={x}
              y={pad.t}
              width={slot}
              height={innerH}
              className="chart-hit"
              onMouseEnter={() => setActive(index)}
            />
          );
        })}
        {active != null && (
          <line
            x1={salePoints[active].x}
            x2={salePoints[active].x}
            y1={pad.t}
            y2={base}
            className="chart-guide"
          />
        )}
        {salePoints.map((pointAt, index) =>
          index === 0 || index === rows.length - 1 || index % 4 === 0 ? (
            <text
              key={rows[index].date}
              x={pointAt.x}
              y={height - 8}
              className="chart-label"
              textAnchor={index === 0 ? "start" : index === rows.length - 1 ? "end" : "middle"}
            >
              {dayLabel(rows[index].date)}
            </text>
          ) : null,
        )}
      </svg>
      {current && (
        <div
          className="chart-tip"
          style={{
            left: `${(salePoints[active].x / width) * 100}%`,
            transform: salePoints[active].x < width * 0.18 ? "translateX(0)" : salePoints[active].x > width * 0.82 ? "translateX(-100%)" : "translateX(-50%)",
          }}
        >
          <strong>{dayLabel(current.date)}</strong>
          <span>Sales {money(current.sales)}</span>
          <span>Purchases {money(current.purchases)}</span>
        </div>
      )}
    </div>
  );
}

export function StockChart({ rows }) {
  const max = Math.max(1, ...rows.map((row) => Number(row.value) || 0));
  return (
    <ul className="bars">
      {rows.map((row) => {
        const width = `${Math.max(2, (Number(row.value) / max) * 100)}%`;
        return (
          <li key={row.name}>
            <span className="bar-name">{row.name}</span>
            <span className="bar-track" aria-hidden="true">
              <span className="bar-fill" style={{ width }} />
            </span>
            <span className="bar-value">{money(row.value)}</span>
          </li>
        );
      })}
    </ul>
  );
}
