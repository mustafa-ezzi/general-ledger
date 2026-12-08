import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import { Banner, EmptyState, Modal, PageHeader, TableSkeleton } from "../components/Ui";
import { qty } from "../format";

const emptyForm = { name: "", is_active: true, is_default: false };

export default function Warehouses() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [form, setForm] = useState(null);
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(null);

  function load() {
    setLoading(true);
    return api("/warehouses/", { params: { page_size: 200 } })
      .then((data) => {
        setRows(data.results || data || []);
        setError("");
      })
      .catch((err) => setError(errorText(err)))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    load();
  }, []);

  async function onSubmit(event) {
    event.preventDefault();
    if (!form.name.trim()) {
      setFormError("Enter a warehouse name.");
      return;
    }
    setBusy(true);
    setFormError("");
    try {
      if (form.id) {
        await api(`/warehouses/${form.id}/`, {
          method: "PUT",
          body: { name: form.name.trim(), is_active: form.is_active, is_default: form.is_default },
        });
      } else {
        await api("/warehouses/", {
          method: "POST",
          body: { name: form.name.trim(), is_active: form.is_active, is_default: form.is_default },
        });
      }
      setForm(null);
      await load();
    } catch (err) {
      setFormError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function removeWarehouse() {
    setBusy(true);
    setError("");
    try {
      await api(`/warehouses/${pending.id}/`, { method: "DELETE" });
      setPending(null);
      await load();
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
        title="Warehouses"
        actions={<button className="btn" type="button" onClick={() => { setFormError(""); setForm({ ...emptyForm }); }}>Add warehouse</button>}
      />
      <Banner>{error}</Banner>
      {loading && rows.length === 0 && <TableSkeleton columns={5} />}
      {!loading && rows.length === 0 && (
        <EmptyState
          title="No warehouses yet"
          action={<button className="btn" type="button" onClick={() => setForm({ ...emptyForm })}>Add warehouse</button>}
        />
      )}
      {rows.length > 0 && (
        <div className={`table-card ${loading ? "dim" : ""}`}>
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Status</th>
                <th className="num">Products with stock</th>
                <th className="num">Quantity</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>
                    <strong>{row.name}</strong>
                    {row.is_default && <span className="pill type-both" style={{ marginLeft: "0.45rem" }}>Default</span>}
                  </td>
                  <td>{row.is_active ? "Active" : "Inactive"}</td>
                  <td className="num">{row.product_count || 0}</td>
                  <td className="num">{qty(row.stock_quantity || 0)}</td>
                  <td className="actions">
                    <button
                      className="btn ghost small"
                      type="button"
                      onClick={() => {
                        setFormError("");
                        setForm({
                          id: row.id,
                          name: row.name,
                          is_active: row.is_active,
                          is_default: row.is_default,
                        });
                      }}
                    >
                      Edit
                    </button>
                    <button className="btn danger small" type="button" onClick={() => setPending(row)}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {form && (
        <Modal title={form.id ? "Edit warehouse" : "Add warehouse"} onClose={() => setForm(null)}>
          <form onSubmit={onSubmit}>
            <Banner>{formError}</Banner>
            <label className="field">
              <span>Name</span>
              <input value={form.name} onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))} />
            </label>
            <label className="check" style={{ marginTop: "0.7rem" }}>
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(event) => setForm((current) => ({ ...current, is_active: event.target.checked }))}
              />
              <span>Active</span>
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={form.is_default}
                onChange={(event) => setForm((current) => ({ ...current, is_default: event.target.checked }))}
              />
              <span>Default warehouse</span>
            </label>
            <div className="form-actions">
              <button className="btn ghost" type="button" onClick={() => setForm(null)}>Cancel</button>
              <button className="btn" type="submit" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
            </div>
          </form>
        </Modal>
      )}
      {pending && (
        <Modal title={`Delete ${pending.name}?`} onClose={() => setPending(null)}>
          <p>Only empty warehouses with no invoice history can be deleted.</p>
          <div className="form-actions">
            <button className="btn ghost" type="button" onClick={() => setPending(null)}>Keep it</button>
            <button className="btn danger" type="button" disabled={busy} onClick={removeWarehouse}>Delete</button>
          </div>
        </Modal>
      )}
    </div>
  );
}
