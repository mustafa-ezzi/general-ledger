import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import { Banner, PageHeader } from "../components/Ui";

const empty = { name: "", party_type: "customer", phone: "", address: "" };

export default function Parties() {
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState(empty);
  const [error, setError] = useState("");
  const [flash, setFlash] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    const data = await api("/parties/", { params: { page_size: 200 } });
    setRows(data.results || []);
  }

  useEffect(() => {
    let live = true;
    api("/parties/", { params: { page_size: 200 } })
      .then((data) => {
        if (live) setRows(data.results || []);
      })
      .catch((err) => {
        if (live) setError(errorText(err));
      });
    return () => {
      live = false;
    };
  }, []);

  function update(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function onSubmit(event) {
    event.preventDefault();
    if (!form.name.trim()) {
      setError("Enter a name.");
      return;
    }
    setBusy(true);
    setError("");
    setFlash("");
    try {
      if (form.id) {
        await api(`/parties/${form.id}/`, { method: "PATCH", body: form });
        setFlash("Saved.");
      } else {
        await api("/parties/", { method: "POST", body: form });
        setFlash("Added.");
      }
      setForm(empty);
      await load();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <PageHeader title="Customers and suppliers" />
      <div className="parties-layout">
        <form className="card" onSubmit={onSubmit}>
          <h2>{form.id ? "Edit party" : "Add a party"}</h2>
          <Banner tone="ok">{flash}</Banner>
          <Banner>{error}</Banner>
          <label className="field">
            <span>Name</span>
            <input value={form.name} onChange={(event) => update("name", event.target.value)} />
          </label>
          <label className="field">
            <span>Role</span>
            <select value={form.party_type} onChange={(event) => update("party_type", event.target.value)}>
              <option value="customer">Customer</option>
              <option value="supplier">Supplier</option>
              <option value="both">Both</option>
            </select>
          </label>
          <label className="field">
            <span>Phone</span>
            <input value={form.phone} onChange={(event) => update("phone", event.target.value)} />
          </label>
          <label className="field">
            <span>Address</span>
            <textarea rows="3" value={form.address} onChange={(event) => update("address", event.target.value)} />
          </label>
          <div className="form-actions">
            {form.id && (
              <button className="btn ghost" type="button" onClick={() => { setForm(empty); setError(""); setFlash(""); }}>
                New party
              </button>
            )}
            <button className="btn" type="submit" disabled={busy}>{busy ? "Saving…" : form.id ? "Save changes" : "Add party"}</button>
          </div>
        </form>
        <div className="table-card">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Role</th>
                <th>Phone</th>
              </tr>
            </thead>
            <tbody>
              {rows.length === 0 && (
                <tr>
                  <td colSpan="3" className="hint">No one here yet.</td>
                </tr>
              )}
              {rows.map((row) => (
                <tr key={row.id} className="click" onClick={() => { setForm(row); setError(""); setFlash(""); }}>
                  <td>
                    <strong>{row.name}</strong>
                    {row.address && <p className="hint">{row.address}</p>}
                  </td>
                  <td><span className={`pill type-${row.party_type}`}>{row.party_type}</span></td>
                  <td>{row.phone || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
