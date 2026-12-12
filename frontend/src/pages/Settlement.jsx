import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api";
import { Banner, EmptyState, PageHeader, TableSkeleton } from "../components/Ui";
import { formatDate, money, todayISO } from "../format";

function DuePill({ status }) {
  const label = status === "paid" ? "Paid" : status === "partial" ? "Partial" : "Unpaid";
  const tone = status === "paid" ? "confirmed" : status === "partial" ? "draft" : "cancelled";
  return <span className={`pill pill-${tone}`}>{label}</span>;
}

const configs = {
  receivable: {
    title: "Receivables",
    listApi: "/receivables/parties/",
    detailApi: (id) => `/receivables/parties/${id}/`,
    payApi: "/receivables/payments/",
    partyRole: "customer",
    empty: "No customer dues right now.",
    settleLabel: "Receive payment",
    settledWord: "Received",
    actionVerb: "Receive",
    invoiceBase: "/sales",
    pickHint: "Select a customer to see open sales invoices and record a receipt.",
  },
  payable: {
    title: "Payables",
    listApi: "/payables/parties/",
    detailApi: (id) => `/payables/parties/${id}/`,
    payApi: "/payables/payments/",
    partyRole: "supplier",
    empty: "No supplier dues right now.",
    settleLabel: "Make payment",
    settledWord: "Paid",
    actionVerb: "Pay",
    invoiceBase: "/purchases",
    pickHint: "Select a supplier to see open purchase invoices and record a payment.",
  },
};


export default function Settlement({ kind }) {
  const meta = configs[kind];
  const [parties, setParties] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [flash, setFlash] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ amount: "", date: todayISO(), method: "cash", remarks: "" });

  const selected = useMemo(
    () => parties.find((row) => row.id === selectedId) || null,
    [parties, selectedId]
  );

  async function loadParties() {
    setLoading(true);
    try {
      const rows = await api(meta.listApi);
      setParties(rows || []);
      setError("");
      return rows || [];
    } catch (err) {
      setError(errorText(err));
      return [];
    } finally {
      setLoading(false);
    }
  }

  async function loadDetail(partyId) {
    if (!partyId) {
      setDetail(null);
      return;
    }
    setDetailLoading(true);
    try {
      const data = await api(meta.detailApi(partyId));
      setDetail(data);
      setForm((current) => ({
        ...current,
        amount: data.due && Number(data.due) > 0 ? String(data.due) : "",
      }));
      setError("");
    } catch (err) {
      setDetail(null);
      setError(errorText(err));
    } finally {
      setDetailLoading(false);
    }
  }

  useEffect(() => {
    let live = true;
    setSelectedId(null);
    setDetail(null);
    setFlash("");
    setForm({ amount: "", date: todayISO(), method: "cash", remarks: "" });
    api(meta.listApi)
      .then((rows) => {
        if (!live) return;
        setParties(rows || []);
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
  }, [meta.listApi]);

  useEffect(() => {
    if (selectedId) loadDetail(selectedId);
  }, [selectedId, meta.listApi]);

  function pickParty(id) {
    setFlash("");
    setSelectedId(id);
  }

  async function onSubmit(event) {
    event.preventDefault();
    if (!selectedId) return;
    setBusy(true);
    setError("");
    setFlash("");
    try {
      const data = await api(meta.payApi, {
        method: "POST",
        body: {
          party_id: selectedId,
          amount: form.amount,
          date: form.date,
          method: form.method,
          remarks: form.remarks,
        },
      });
      setDetail(data);
      setFlash(`${meta.actionVerb} recorded.`);
      setForm({
        amount: data.due && Number(data.due) > 0 ? String(data.due) : "",
        date: todayISO(),
        method: "cash",
        remarks: "",
      });
      const rows = await loadParties();
      if (Number(data.due) <= 0 && !rows.some((row) => row.id === selectedId)) {
        setSelectedId(null);
        setDetail(null);
      }
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <PageHeader
        title={meta.title}
        actions={<Link className="btn ghost" to="/party-ledger">Party ledger</Link>}
      />
      <Banner tone="ok">{flash}</Banner>
      <Banner>{error}</Banner>

      <div className="settlement-layout">
        <div className="table-card settlement-parties">
          <div className="panel-head">
            <h2>Parties with dues</h2>
          </div>
          {loading && parties.length === 0 && <TableSkeleton columns={3} />}
          {!loading && parties.length === 0 && <EmptyState title={meta.empty} />}
          {parties.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>Party</th>
                  <th className="num">Due</th>
                </tr>
              </thead>
              <tbody>
                {parties.map((row) => (
                  <tr
                    key={row.id}
                    className={row.id === selectedId ? "click active-row" : "click"}
                    onClick={() => pickParty(row.id)}
                  >
                    <td>
                      <strong>{row.name}</strong>
                      {row.phone && <p className="hint">{row.phone}</p>}
                    </td>
                    <td className="num">
                      <strong>{money(row.due)}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="settlement-detail">
          {!selectedId && (
            <div className="card">
              <h2>{meta.title}</h2>
              <p className="hint">{meta.pickHint}</p>
            </div>
          )}

          {selectedId && detailLoading && !detail && <TableSkeleton columns={4} />}

          {detail && (
            <>
              <div className="card settlement-summary">
                <div className="panel-head">
                  <div>
                    <h2>{detail.party.name}</h2>
                    {detail.party.phone && <p className="hint">{detail.party.phone}</p>}
                  </div>
                  <span className={`pill pill-${Number(detail.due) > 0 ? "draft" : "confirmed"}`}>
                    {Number(detail.due) > 0 ? "Open" : "Settled"}
                  </span>
                </div>
                <div className="settlement-stats">
                  <div>
                    <span>Billed</span>
                    <strong>{money(detail.billed)}</strong>
                  </div>
                  <div>
                    <span>{meta.settledWord}</span>
                    <strong>{money(detail.settled)}</strong>
                  </div>
                  <div>
                    <span>Due</span>
                    <strong>{money(detail.due)}</strong>
                  </div>
                </div>
              </div>

              {Number(detail.due) > 0 && (
                <form className="card" onSubmit={onSubmit}>
                  <h2>{meta.settleLabel}</h2>
                  <div className="settlement-form">
                    <label className="field">
                      <span>Amount</span>
                      <input
                        inputMode="decimal"
                        value={form.amount}
                        onChange={(event) => setForm((current) => ({ ...current, amount: event.target.value }))}
                        required
                      />
                    </label>
                    <label className="field">
                      <span>Date</span>
                      <input
                        type="date"
                        value={form.date}
                        onChange={(event) => setForm((current) => ({ ...current, date: event.target.value }))}
                        required
                      />
                    </label>
                    <label className="field">
                      <span>Payment by</span>
                      <select
                        value={form.method}
                        onChange={(event) => setForm((current) => ({ ...current, method: event.target.value }))}
                        required
                      >
                        <option value="cash">Cash</option>
                        <option value="bank">Bank</option>
                      </select>
                    </label>
                    <label className="field grow">
                      <span>Remarks</span>
                      <input
                        value={form.remarks}
                        onChange={(event) => setForm((current) => ({ ...current, remarks: event.target.value }))}
                        placeholder="Optional note"
                      />
                    </label>
                  </div>
                  <div className="form-actions">
                    <button className="btn ghost" type="button" onClick={() => setForm((current) => ({ ...current, amount: String(detail.due) }))}>
                      Full due
                    </button>
                    <button className="btn" type="submit" disabled={busy}>
                      {busy ? "Saving…" : meta.actionVerb}
                    </button>
                  </div>
                </form>
              )}

              <div className="table-card">
                <div className="panel-head">
                  <h2>Invoices</h2>
                </div>
                <table>
                  <thead>
                    <tr>
                      <th>Invoice</th>
                      <th>Date</th>
                      <th className="num">Total</th>
                      <th className="num">{meta.settledWord}</th>
                      <th className="num">Due</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.invoices.length === 0 && (
                      <tr>
                        <td colSpan="6" className="hint">No confirmed invoices.</td>
                      </tr>
                    )}
                    {detail.invoices.map((row) => (
                      <tr key={row.id}>
                        <td>
                          <Link to={`${meta.invoiceBase}/${row.id}`}>{row.number}</Link>
                        </td>
                        <td>{formatDate(row.date)}</td>
                        <td className="num">{money(row.total)}</td>
                        <td className="num">{money(row.paid)}</td>
                        <td className="num"><strong>{money(row.due)}</strong></td>
                        <td><DuePill status={row.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="table-card">
                <div className="panel-head">
                  <h2>Payments</h2>
                </div>
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>By</th>
                      <th className="num">Amount</th>
                      <th>Remarks</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.payments.length === 0 && (
                      <tr>
                        <td colSpan="4" className="hint">No payments yet.</td>
                      </tr>
                    )}
                    {detail.payments.map((row) => (
                      <tr key={row.id}>
                        <td>{formatDate(row.date)}</td>
                        <td>{row.method === "bank" ? "Bank" : "Cash"}</td>
                        <td className="num">{money(row.amount)}</td>
                        <td>{row.remarks || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {selected && !detail && !detailLoading && (
            <div className="card">
              <h2>{selected.name}</h2>
              <p className="hint">Could not load this party.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
