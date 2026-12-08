import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, errorText } from "../api";
import { Banner, EmptyState, Modal, PageHeader, Pager, StatusPill, TableSkeleton } from "../components/Ui";
import { formatDate, money } from "../format";
import { invoiceKinds } from "../invoiceKind";

const filters = ["all", "draft", "confirmed", "cancelled"];

export default function InvoiceList({ kind }) {
  const meta = invoiceKinds[kind];
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("all");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setPage(1);
    setStatus("all");
    setSearch("");
    setQuery("");
  }, [kind]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setPage(1);
      setQuery(search.trim());
    }, 250);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    let live = true;
    setLoading(true);
    api(meta.api, {
      params: { page, page_size: 12, search: query, status: status === "all" ? "" : status },
    })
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
  }, [meta.api, page, query, status]);

  async function removeInvoice() {
    setBusy(true);
    setError("");
    try {
      await api(`${meta.api}${pending.id}/`, { method: "DELETE" });
      setPending(null);
      const data = await api(meta.api, {
        params: { page, page_size: 12, search: query, status: status === "all" ? "" : status },
      });
      setRows(data.results || []);
      setCount(data.count || 0);
    } catch (err) {
      setError(errorText(err));
      setPending(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <PageHeader
        title={meta.title}
        actions={<Link className="btn" to={`${meta.base}/new`}>New {meta.singular.toLowerCase()}</Link>}
      />
      <Banner>{error}</Banner>
      <div className="filters">
        <div className="seg" role="tablist">
          {filters.map((item) => (
            <button
              key={item}
              type="button"
              className={item === status ? "active" : ""}
              onClick={() => { setStatus(item); setPage(1); }}
            >
              {item}
            </button>
          ))}
        </div>
        <label className="field grow">
          <span>Search</span>
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Number or name" />
        </label>
      </div>
      {loading && rows.length === 0 && <TableSkeleton columns={7} />}
      {!loading && rows.length === 0 && (
        <EmptyState
          title={query || status !== "all" ? "Nothing matches" : meta.empty}
          action={status === "all" && !query && <Link className="btn" to={`${meta.base}/new`}>New {meta.singular.toLowerCase()}</Link>}
        />
      )}
      {rows.length > 0 && (
        <div className={`table-card ${loading ? "dim" : ""}`}>
          <table>
            <thead>
              <tr>
                <th>Number</th>
                <th>Date</th>
                <th>{meta.partyLabel}</th>
                <th>Warehouse</th>
                <th>Products</th>
                <th>Status</th>
                <th className="num">Total</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="click" onClick={() => navigate(`${meta.base}/${row.id}`)}>
                  <td><strong>{row.number}</strong></td>
                  <td>{formatDate(row.date)}</td>
                  <td>{row.party_name}</td>
                  <td>{row.warehouse_name || "—"}</td>
                  <td>{(row.lines || []).map((line) => line.product_name).filter(Boolean).join(", ") || "—"}</td>
                  <td><StatusPill status={row.status} /></td>
                  <td className="num">{money(row.total)}</td>
                  <td className="actions" onClick={(event) => event.stopPropagation()}>
                    {meta.key === "sale" && (
                      <Link className="btn ghost small" to={`/sales/${row.id}/challan`}>Challan</Link>
                    )}
                    <Link className="btn ghost small" to={`${meta.base}/${row.id}`}>Invoice</Link>
                    {row.status !== "cancelled" && (
                      <Link className="btn ghost small" to={`${meta.base}/${row.id}/edit`}>Edit</Link>
                    )}
                    <button
                      className="btn danger small"
                      type="button"
                      onClick={() => setPending(row)}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager page={page} count={count} pageSize={12} onPage={setPage} />
      {pending && (
        <Modal title={`Delete ${pending.number}?`} onClose={() => setPending(null)}>
          <p>
            {pending.status === "confirmed"
              ? meta.key === "purchase"
                ? "The quantities on this invoice will come out of stock."
                : "The quantities on this invoice will go back into stock."
              : "Stock will not change."}
          </p>
          <div className="form-actions">
            <button className="btn ghost" type="button" onClick={() => setPending(null)}>Keep it</button>
            <button className="btn danger" type="button" disabled={busy} onClick={removeInvoice}>Delete</button>
          </div>
        </Modal>
      )}
    </div>
  );
}
