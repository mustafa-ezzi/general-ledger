import { useEffect, useState } from "react";
import { api, errorText, uploadFile } from "../api";
import { Banner, EmptyState, Modal, PageHeader, Pager, TableSkeleton } from "../components/Ui";
import { money, qty, stockLabel, stockTone } from "../format";

const emptyForm = {
  name: "",
  brand: "",
  size: "",
  image_url: "",
  unit: "pcs",
  purchase_unit: "",
  units_per_purchase: "1",
  sale_rate: "",
  purchase_rate: "",
  opening_quantity: "0",
  warehouse_id: "",
  is_active: true,
};

export default function Products() {
  const [rows, setRows] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [form, setForm] = useState(null);
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [warehouses, setWarehouses] = useState([]);

  useEffect(() => {
    api("/warehouses/", { params: { active: "1", page_size: 200 } })
      .then((data) => {
        const list = data.results || data || [];
        setWarehouses(list);
        const preferred = list.find((row) => row.is_default) || list[0];
        if (preferred) {
          setForm((current) => (current && !current.id && !current.warehouse_id
            ? { ...current, warehouse_id: String(preferred.id) }
            : current));
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      setPage(1);
      setQuery(input.trim());
    }, 250);
    return () => clearTimeout(timer);
  }, [input]);

  useEffect(() => {
    let live = true;
    setLoading(true);
    api("/products/", { params: { search: query, page, page_size: 12 } })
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
  }, [query, page]);

  function update(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function onSubmit(event) {
    event.preventDefault();
    if (!form.name.trim() || !form.unit.trim()) {
      setFormError("Name and sale unit are required.");
      return;
    }
    if (form.sale_rate === "" || form.purchase_rate === "") {
      setFormError("Enter a purchase price and a sales price.");
      return;
    }
    const purchaseUnit = (form.purchase_unit || "").trim();
    const factor = Number(form.units_per_purchase || "1");
    if (purchaseUnit && purchaseUnit.toLowerCase() !== form.unit.trim().toLowerCase()) {
      if (!(factor > 0)) {
        setFormError("Enter how many sale units equal one purchase unit.");
        return;
      }
    }
    setBusy(true);
    setFormError("");
    const payload = {
      name: form.name,
      brand: form.brand,
      size: form.size,
      image_url: form.image_url,
      unit: form.unit,
      purchase_unit: purchaseUnit,
      units_per_purchase: purchaseUnit && purchaseUnit.toLowerCase() !== form.unit.trim().toLowerCase()
        ? String(form.units_per_purchase || "1")
        : "1",
      sale_rate: form.sale_rate,
      purchase_rate: form.purchase_rate,
      is_active: form.is_active,
    };
    try {
      if (form.id) {
        await api(`/products/${form.id}/`, { method: "PATCH", body: payload });
      } else {
        await api("/products/", {
          method: "POST",
          body: {
            ...payload,
            opening_quantity: form.opening_quantity || "0",
            warehouse_id: form.warehouse_id ? Number(form.warehouse_id) : null,
          },
        });
      }
      setForm(null);
      setPage(1);
      setQuery((value) => value);
      const data = await api("/products/", { params: { search: query, page: form.id ? page : 1, page_size: 12 } });
      setRows(data.results || []);
      setCount(data.count || 0);
    } catch (err) {
      setFormError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function removeProduct(row) {
    if (!window.confirm(`Delete ${row.name}? Its picture will be removed too.`)) return;
    setBusy(true);
    setError("");
    setFormError("");
    try {
      await api(`/products/${row.id}/`, { method: "DELETE" });
      setForm(null);
      const data = await api("/products/", { params: { search: query, page, page_size: 12 } });
      setRows(data.results || []);
      setCount(data.count || 0);
    } catch (err) {
      const message = errorText(err);
      if (form && form.id === row.id) setFormError(message);
      else setError(message);
    } finally {
      setBusy(false);
    }
  }

  async function onPicture(event) {
    const file = event.target.files && event.target.files[0];
    event.target.value = "";
    if (!file) return;
    setUploading(true);
    setFormError("");
    try {
      const stored = await uploadFile("/products/images/", file);
      update("image_url", stored.image_url);
    } catch (err) {
      setFormError(errorText(err));
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="page">
      <PageHeader
        title="Products"
        actions={(
          <button
            className="btn"
            type="button"
            onClick={() => {
              setFormError("");
              const preferred = warehouses.find((row) => row.is_default) || warehouses[0];
              setForm({ ...emptyForm, warehouse_id: preferred ? String(preferred.id) : "" });
            }}
          >
            Add product
          </button>
        )}
      />
      <Banner>{error}</Banner>
      <div className="filters">
        <label className="field grow">
          <span>Search</span>
          <input value={input} onChange={(event) => setInput(event.target.value)} placeholder="Name, brand, or code" />
        </label>
      </div>
      {loading && rows.length === 0 && <TableSkeleton columns={8} />}
      {!loading && rows.length === 0 && (
        <EmptyState
          title={query ? "No products match" : "No products yet"}
          action={!query && <button className="btn" type="button" onClick={() => setForm(emptyForm)}>Add product</button>}
        />
      )}
      {rows.length > 0 && (
        <div className={`table-card ${loading ? "dim" : ""}`}>
          <table>
            <thead>
              <tr>
                <th></th>
                <th>Product</th>
                <th>Brand</th>
                <th>Size</th>
                <th>Code</th>
                <th className="num">On hand</th>
                <th className="num">Purchase price</th>
                <th className="num">Sales price</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className={row.is_active ? "" : "inactive"}>
                  <td className="picture-cell">
                    {row.image_url ? <img src={row.image_url} alt="" /> : <span className="picture-empty" />}
                  </td>
                  <td>
                    <strong>{row.name}</strong>
                    {!row.is_active && <span className="pill pill-cancelled">Inactive</span>}
                  </td>
                  <td>{row.brand}</td>
                  <td>{row.size}</td>
                  <td>{row.sku}</td>
                  <td className="num">
                    <span className={`tag ${stockTone(row)}`}>
                      {stockLabel(row)}
                    </span>
                  </td>
                  <td className="num">{money(row.purchase_rate)}</td>
                  <td className="num">{money(row.sale_rate)}</td>
                  <td className="actions">
                    <button
                      className="btn danger small"
                      type="button"
                      onClick={() => removeProduct(row)}
                    >
                      Delete
                    </button>
                    <button
                      className="btn ghost small"
                      type="button"
                      onClick={() => {
                        setFormError("");
                        setForm({
                          id: row.id,
                          name: row.name,
                          sku: row.sku,
                          brand: row.brand || "",
                          size: row.size || "",
                          image_url: row.image_url || "",
                          unit: row.unit,
                          purchase_unit: row.purchase_unit || "",
                          units_per_purchase: row.units_per_purchase != null ? String(row.units_per_purchase) : "1",
                          sale_rate: row.sale_rate,
                          purchase_rate: row.purchase_rate,
                          is_active: row.is_active,
                        });
                      }}
                    >
                      Edit
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pager page={page} count={count} pageSize={12} onPage={setPage} />
      {form && (
        <Modal title={form.id ? "Edit product" : "Add product"} onClose={() => setForm(null)}>
          <form onSubmit={onSubmit}>
            <Banner>{formError}</Banner>
            <div className="form-grid">
              <label className="field wide">
                <span>Product name</span>
                <input value={form.name} onChange={(event) => update("name", event.target.value)} />
              </label>
              <label className="field">
                <span>Product code</span>
                <input value={form.sku || ""} readOnly placeholder="Assigned on save" />
              </label>
              <label className="field">
                <span>Product brand</span>
                <input value={form.brand} onChange={(event) => update("brand", event.target.value)} />
              </label>
              <label className="field">
                <span>Product size</span>
                <input value={form.size} onChange={(event) => update("size", event.target.value)} />
              </label>
              <label className="field wide">
                <span>Product picture</span>
                <div className="picture-row">
                  {form.image_url ? <img className="picture-preview" src={form.image_url} alt="" /> : <span className="picture-empty" />}
                  <div>
                    <input
                      type="file"
                      accept="image/jpeg,image/png,image/webp,image/gif"
                      onChange={onPicture}
                      disabled={uploading}
                    />
                    {form.image_url && (
                      <button className="btn ghost small" type="button" onClick={() => update("image_url", "")}>
                        Remove picture
                      </button>
                    )}
                  </div>
                </div>
              </label>
              <label className="field">
                <span>Sale unit</span>
                <input value={form.unit} onChange={(event) => update("unit", event.target.value)} list="units" placeholder="pcs" />
                <datalist id="units">
                  <option value="pcs" />
                  <option value="kg" />
                  <option value="ltr" />
                  <option value="bag" />
                  <option value="box" />
                </datalist>
              </label>
              <label className="field">
                <span>Purchase unit</span>
                <input
                  value={form.purchase_unit}
                  onChange={(event) => update("purchase_unit", event.target.value)}
                  list="units"
                  placeholder="Same as sale unit"
                />
              </label>
              <label className="field wide">
                <span>1 {form.purchase_unit.trim() || form.unit || "purchase unit"} =</span>
                <div className="unit-convert">
                  <input
                    inputMode="decimal"
                    value={form.units_per_purchase}
                    onChange={(event) => update("units_per_purchase", event.target.value)}
                    disabled={!form.purchase_unit.trim() || form.purchase_unit.trim().toLowerCase() === form.unit.trim().toLowerCase()}
                  />
                  <span>{form.unit || "sale units"}</span>
                </div>
                <small className="hint">Example: purchase kg, sale pcs, and 1 kg = 10 pcs.</small>
              </label>
              <label className="field">
                <span>Purchase price {form.purchase_unit.trim() ? `per ${form.purchase_unit.trim()}` : ""}</span>
                <input inputMode="decimal" value={form.purchase_rate} onChange={(event) => update("purchase_rate", event.target.value)} />
              </label>
              <label className="field">
                <span>Sales price per {form.unit || "unit"}</span>
                <input inputMode="decimal" value={form.sale_rate} onChange={(event) => update("sale_rate", event.target.value)} />
              </label>
              {!form.id && (
                <>
                  <label className="field">
                    <span>Opening quantity ({form.unit || "sale unit"})</span>
                    <input inputMode="decimal" value={form.opening_quantity} onChange={(event) => update("opening_quantity", event.target.value)} />
                  </label>
                  <label className="field">
                    <span>Opening warehouse</span>
                    <select value={form.warehouse_id} onChange={(event) => update("warehouse_id", event.target.value)}>
                      <option value="">Default</option>
                      {warehouses.map((warehouse) => (
                        <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>
                      ))}
                    </select>
                  </label>
                </>
              )}
              {form.id && (
                <label className="check wide">
                  <input
                    type="checkbox"
                    checked={form.is_active}
                    onChange={(event) => update("is_active", event.target.checked)}
                  />
                  Active, so it can be added to new invoices
                </label>
              )}
            </div>
            <div className="form-actions">
              {form.id && (
                <button className="btn danger" type="button" disabled={busy} onClick={() => removeProduct(form)}>
                  Delete
                </button>
              )}
              <button className="btn ghost" type="button" onClick={() => setForm(null)}>Cancel</button>
              <button className="btn" type="submit" disabled={busy || uploading}>{busy || uploading ? "Saving…" : "Save product"}</button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
