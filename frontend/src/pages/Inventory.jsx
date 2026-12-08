import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api";
import { Banner, EmptyState, PageHeader, Pager, TableSkeleton } from "../components/Ui";
import { formatDateTime, money, qty } from "../format";

const sources = [
  { value: "", label: "All types" },
  { value: "opening", label: "Opening" },
  { value: "purchase", label: "Purchase" },
  { value: "sale", label: "Sale" },
  { value: "reversal", label: "Reversal" },
];

export default function Inventory() {
  const [rows, setRows] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [products, setProducts] = useState([]);
  const [filters, setFilters] = useState({ product: "", warehouse: "", source_type: "", date_from: "", date_to: "", search: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [warehouses, setWarehouses] = useState([]);

  useEffect(() => {
    api("/products/", { params: { page_size: 500 } })
      .then((data) => setProducts(data.results || []))
      .catch(() => {});
    api("/warehouses/", { params: { page_size: 200 } })
      .then((data) => setWarehouses(data.results || data || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    let live = true;
    setLoading(true);
    api("/inventory/", { params: { ...filters, page, page_size: 15 } })
      .then((data) => {
        if (!live) return;
        setRows(data.results || []);
        setCount(data.count || 0);
        setError("");
      })
      .catch((err) => {
        if (live) setError(errorText(err));
      })
      .finally(() => {
        if (live) setLoading(false);
      });
    return () => {
      live = false;
    };
  }, [filters, page]);

  function setFilter(field, value) {
    setPage(1);
    setFilters((current) => ({ ...current, [field]: value }));
  }

  return (
    <div className="page">
      <PageHeader title="Inventory" />
      <Banner>{error}</Banner>
      <div className="filters">
        <label className="field">
          <span>Search</span>
          <input value={filters.search} onChange={(event) => setFilter("search", event.target.value)} placeholder="Product or invoice" />
        </label>
        <label className="field">
          <span>Product</span>
          <select value={filters.product} onChange={(event) => setFilter("product", event.target.value)}>
            <option value="">All products</option>
            {products.map((product) => (
              <option key={product.id} value={product.id}>{product.name}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Warehouse</span>
          <select value={filters.warehouse} onChange={(event) => setFilter("warehouse", event.target.value)}>
            <option value="">All warehouses</option>
            {warehouses.map((warehouse) => (
              <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Type</span>
          <select value={filters.source_type} onChange={(event) => setFilter("source_type", event.target.value)}>
            {sources.map((source) => (
              <option key={source.value || "all"} value={source.value}>{source.label}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>From</span>
          <input type="date" value={filters.date_from} onChange={(event) => setFilter("date_from", event.target.value)} />
        </label>
        <label className="field">
          <span>To</span>
          <input type="date" value={filters.date_to} onChange={(event) => setFilter("date_to", event.target.value)} />
        </label>
        <button
          className="btn ghost"
          type="button"
          onClick={() => {
            setPage(1);
            setFilters({ product: "", warehouse: "", source_type: "", date_from: "", date_to: "", search: "" });
          }}
        >
          Clear
        </button>
      </div>
      {loading && rows.length === 0 && <TableSkeleton columns={6} />}
      {!loading && rows.length === 0 && (
        <EmptyState title="No movements match" />
      )}
      {rows.length > 0 && (
        <div className={`table-card ${loading ? "dim" : ""}`}>
          <table>
            <thead>
              <tr>
                <th>When</th>
                <th>Product</th>
                <th>Warehouse</th>
                <th>What</th>
                <th>Invoice</th>
                <th className="num">In</th>
                <th className="num">Out</th>
                <th className="num">Rate</th>
                <th className="num">Balance</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>{formatDateTime(row.occurred_at)}</td>
                  <td>
                    <strong>{row.product_name}</strong>
                    <p className="hint">{row.product_sku}</p>
                  </td>
                  <td>{row.warehouse_name || "—"}</td>
                  <td>{row.note || row.source_type}</td>
                  <td>
                    {row.invoice_id ? (
                      <Link to={`/${row.invoice_kind === "sale" ? "sales" : "purchases"}/${row.invoice_id}`}>
                        {row.invoice_number}
                      </Link>
                    ) : "—"}
                  </td>
                  <td className="num in-num">{row.direction === "in" ? `${qty(row.quantity)} ${row.product_unit}` : "—"}</td>
                  <td className="num out-num">{row.direction === "out" ? `${qty(row.quantity)} ${row.product_unit}` : "—"}</td>
                  <td className="num">{money(row.rate)}</td>
                  <td className="num"><strong>{qty(row.balance_after)} {row.product_unit}</strong></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager page={page} count={count} pageSize={15} onPage={setPage} />
    </div>
  );
}
