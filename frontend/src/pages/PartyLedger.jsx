import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api";
import { Banner, EmptyState, PageHeader, TableSkeleton } from "../components/Ui";
import { formatDate, money } from "../format";

export default function PartyLedger() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => {
      setLoading(true);
      api("/party-ledger/", { params: { search } })
        .then((data) => {
          if (!live) return;
          setRows(data || []);
          setError("");
        })
        .catch((err) => {
          if (live) setError(errorText(err));
        })
        .finally(() => {
          if (live) setLoading(false);
        });
    }, search ? 200 : 0);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [search]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    let live = true;
    setDetailLoading(true);
    api(`/party-ledger/${selectedId}/`)
      .then((data) => {
        if (live) {
          setDetail(data);
          setError("");
        }
      })
      .catch((err) => {
        if (live) {
          setDetail(null);
          setError(errorText(err));
        }
      })
      .finally(() => {
        if (live) setDetailLoading(false);
      });
    return () => {
      live = false;
    };
  }, [selectedId]);

  function entryLink(row) {
    if (row.invoice_kind === "sale" && row.invoice_id) return `/sales/${row.invoice_id}`;
    if (row.invoice_kind === "purchase" && row.invoice_id) return `/purchases/${row.invoice_id}`;
    return null;
  }

  return (
    <div className="page">
      <PageHeader
        title="Party ledger"
        actions={
          <>
            <Link className="btn ghost" to="/receivables">Receivables</Link>
            <Link className="btn ghost" to="/payables">Payables</Link>
          </>
        }
      />
      <Banner>{error}</Banner>

      <div className="settlement-layout">
        <div className="table-card settlement-parties">
          <div className="panel-head">
            <h2>All parties</h2>
          </div>
          <label className="field" style={{ padding: "0 1rem 0.75rem" }}>
            <span>Search</span>
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Name or phone" />
          </label>
          {loading && rows.length === 0 && <TableSkeleton columns={3} />}
          {!loading && rows.length === 0 && <EmptyState title="No ledger activity yet." />}
          {rows.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>Party</th>
                  <th className="num">Receivable</th>
                  <th className="num">Payable</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr
                    key={row.id}
                    className={row.id === selectedId ? "click active-row" : "click"}
                    onClick={() => setSelectedId(row.id)}
                  >
                    <td>
                      <strong>{row.name}</strong>
                      {row.phone && <p className="hint">{row.phone}</p>}
                    </td>
                    <td className="num">{money(row.receivable_due)}</td>
                    <td className="num">{money(row.payable_due)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="settlement-detail">
          {!selectedId && (
            <div className="card">
              <h2>Party statement</h2>
              <p className="hint">Select a party to see invoices and payments with running receivable and payable balances.</p>
            </div>
          )}

          {selectedId && detailLoading && !detail && <TableSkeleton columns={5} />}

          {detail && (
            <>
              <div className="card settlement-summary">
                <div className="panel-head">
                  <div>
                    <h2>{detail.party.name}</h2>
                    {detail.party.phone && <p className="hint">{detail.party.phone}</p>}
                    {detail.party.address && <p className="hint">{detail.party.address}</p>}
                  </div>
                </div>
                <div className="settlement-stats">
                  <div>
                    <span>Receivable due</span>
                    <strong>{money(detail.receivable_due)}</strong>
                  </div>
                  <div>
                    <span>Payable due</span>
                    <strong>{money(detail.payable_due)}</strong>
                  </div>
                </div>
              </div>

              <div className="table-card">
                <div className="panel-head">
                  <h2>Ledger</h2>
                </div>
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Entry</th>
                      <th className="num">Receivable</th>
                      <th className="num">Payable</th>
                      <th className="num">AR bal.</th>
                      <th className="num">AP bal.</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.entries.length === 0 && (
                      <tr>
                        <td colSpan="6" className="hint">No entries.</td>
                      </tr>
                    )}
                    {detail.entries.map((row, index) => {
                      const href = entryLink(row);
                      return (
                        <tr key={`${row.type}-${row.invoice_id || index}-${row.date}`}>
                          <td>{formatDate(row.date)}</td>
                          <td>
                            {href ? <Link to={href}>{row.label}</Link> : row.label}
                            {row.remarks && <p className="hint">{row.remarks}</p>}
                          </td>
                          <td className="num">{Number(row.receivable) ? money(row.receivable) : "—"}</td>
                          <td className="num">{Number(row.payable) ? money(row.payable) : "—"}</td>
                          <td className="num">{money(row.receivable_balance)}</td>
                          <td className="num">{money(row.payable_balance)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
