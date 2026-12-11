import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, errorText } from "../api";
import ProductPicker from "../components/ProductPicker";
import { Banner, FormSkeleton, PageHeader } from "../components/Ui";
import { cleanDecimal, discountFromPercent, lineAmount, money, percentFromDiscount, purchaseUnitOf, qty, subtractMoney, sumMoney, todayISO, unitsPerPurchase } from "../format";
import { invoiceKinds } from "../invoiceKind";

function blankLine(key) {
  return { key, line_type: "product", product_id: "", name: "", quantity: "1", rate: "", tax_percent: "0" };
}

export default function InvoiceForm({ kind }) {
  const meta = invoiceKinds[kind];
  const { id } = useParams();
  const navigate = useNavigate();
  const keyRef = useRef(1);
  const productRefs = useRef([]);
  const [partyId, setPartyId] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [date, setDate] = useState(todayISO());
  const [notes, setNotes] = useState("");
  const [lines, setLines] = useState([blankLine("new-1")]);
  const [parties, setParties] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [products, setProducts] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [booting, setBooting] = useState(Boolean(id));
  const [status, setStatus] = useState("draft");
  const [heldQty, setHeldQty] = useState({});
  const [discountPercent, setDiscountPercent] = useState("0");
  const [discountAmount, setDiscountAmount] = useState("0");
  const discountBy = useRef("percent");
  const percentRef = useRef("0");
  const amountRef = useRef("0");

  useEffect(() => {
    let live = true;
    Promise.all([
      api("/parties/", { params: { role: meta.partyRole, page_size: 500 } }),
      api("/warehouses/", { params: { active: "1", page_size: 500 } }),
    ])
      .then(([partyData, warehouseData]) => {
        if (!live) return;
        setParties(partyData.results || []);
        const list = warehouseData.results || warehouseData || [];
        setWarehouses(list);
        if (!id) {
          const preferred = list.find((row) => row.is_default) || list[0];
          if (preferred) setWarehouseId(String(preferred.id));
        }
      })
      .catch((err) => {
        if (live) setError(errorText(err));
      });
    return () => {
      live = false;
    };
  }, [meta.partyRole, id]);

  useEffect(() => {
    let live = true;
    const params = { page_size: 500 };
    if (warehouseId) params.warehouse = warehouseId;
    api("/products/", { params })
      .then((productData) => {
        if (!live) return;
        const rows = productData.results || [];
        setProducts(
          rows.map((row) => ({
            ...row,
            quantity_on_hand:
              row.warehouse_quantity != null ? row.warehouse_quantity : row.quantity_on_hand,
          }))
        );
      })
      .catch((err) => {
        if (live) setError(errorText(err));
      });
    return () => {
      live = false;
    };
  }, [warehouseId]);

  useEffect(() => {
    if (id) return;
    setPartyId("");
    setDate(todayISO());
    setNotes("");
    setLines([blankLine("new-1")]);
    discountBy.current = "percent";
    percentRef.current = "0";
    amountRef.current = "0";
    setDiscountPercent("0");
    setDiscountAmount("0");
    setError("");
    setBooting(false);
  }, [kind, id]);

  useEffect(() => {
    if (!id) return undefined;
    let live = true;
    api(`${meta.api}${id}/`)
      .then((invoice) => {
        if (!live) return;
        if (invoice.status === "cancelled") {
          navigate(`${meta.base}/${id}`, { replace: true });
          return;
        }
        setStatus(invoice.status);
        const held = {};
        if (invoice.status === "confirmed" && meta.key === "sale") {
          invoice.lines.forEach((line) => {
            if (!line.product) return;
            held[String(line.product)] = (held[String(line.product)] || 0) + Number(line.quantity);
          });
        }
        setHeldQty(held);
        setPartyId(String(invoice.party));
        setWarehouseId(invoice.warehouse ? String(invoice.warehouse) : "");
        setDate(invoice.date);
        setNotes(invoice.notes || "");
        discountBy.current = invoice.discount_by || "percent";
        percentRef.current = invoice.discount_percent != null ? String(invoice.discount_percent) : "0";
        amountRef.current = invoice.discount_amount != null ? String(invoice.discount_amount) : "0";
        setDiscountPercent(percentRef.current);
        setDiscountAmount(amountRef.current);
        setLines(
          invoice.lines.map((line) => ({
            key: `line-${line.id}`,
            line_type: line.line_type || "product",
            product_id: line.product ? String(line.product) : "",
            name: line.line_type === "service" ? line.product_name : "",
            quantity: String(line.quantity),
            rate: String(line.rate),
            tax_percent: line.tax_percent != null ? String(line.tax_percent) : "0",
          }))
        );
        setBooting(false);
      })
      .catch((err) => {
        if (!live) return;
        setError(errorText(err));
        setBooting(false);
      });
    return () => {
      live = false;
    };
  }, [id, meta.api, meta.base, navigate]);

  function productFor(line) {
    return products.find((item) => String(item.id) === String(line.product_id));
  }

  function choicesFor(line) {
    return products.filter((product) => product.is_active || String(product.id) === String(line.product_id));
  }

  function setType(index, lineType) {
    setLines((rows) =>
      rows.map((row, rowIndex) => {
        if (rowIndex !== index) return row;
        if (lineType === "service") return { ...row, line_type: "service", product_id: "", tax_percent: "0" };
        return { ...row, line_type: "product", name: "" };
      })
    );
  }

  function setProduct(index, productId) {
    const product = products.find((item) => String(item.id) === String(productId));
    setLines((rows) =>
      rows.map((row, rowIndex) => {
        if (rowIndex !== index) return row;
        return {
          ...row,
          line_type: "product",
          product_id: productId,
          rate: product ? String(product[meta.rateKey]) : row.rate,
        };
      })
    );
  }

  function setLine(index, field, value) {
    setLines((rows) => rows.map((row, rowIndex) => (rowIndex === index ? { ...row, [field]: value } : row)));
  }

  function addLine() {
    keyRef.current += 1;
    const key = `new-${keyRef.current}`;
    setLines((rows) => {
      const next = [...rows, blankLine(key)];
      requestAnimationFrame(() => productRefs.current[next.length - 1]?.focus());
      return next;
    });
  }

  function removeLine(key) {
    setLines((rows) => (rows.length === 1 ? rows : rows.filter((row) => row.key !== key)));
  }

  function rateFor(line) {
    if (line.rate !== "") return line.rate;
    const product = productFor(line);
    return product ? product[meta.rateKey] : "";
  }

  function lineTax(line) {
    return meta.key === "sale" && line.line_type === "product" ? line.tax_percent || "0" : "0";
  }

  const subtotal = sumMoney(lines.map((line) => lineAmount(line.quantity, rateFor(line) || "0", lineTax(line))));
  const payable = subtractMoney(subtotal, discountAmount || "0");

  useEffect(() => {
    if (discountBy.current === "amount") {
      const amount = cleanDecimal(amountRef.current || "0");
      if (amount == null) return;
      const nextPercent = percentFromDiscount(subtotal, amount);
      percentRef.current = nextPercent;
      setDiscountPercent(nextPercent);
      return;
    }
    const percent = cleanDecimal(percentRef.current || "0");
    if (percent == null) return;
    const nextAmount = discountFromPercent(subtotal, percent);
    amountRef.current = nextAmount;
    setDiscountAmount(nextAmount);
  }, [subtotal]);

  function changeDiscountPercent(value) {
    discountBy.current = "percent";
    percentRef.current = value;
    setDiscountPercent(value);
    if (!value.trim()) {
      amountRef.current = "0.00";
      setDiscountAmount("0.00");
      return;
    }
    const percent = cleanDecimal(value);
    if (percent == null) return;
    const nextAmount = discountFromPercent(subtotal, percent);
    amountRef.current = nextAmount;
    setDiscountAmount(nextAmount);
  }

  function changeDiscountAmount(value) {
    discountBy.current = "amount";
    amountRef.current = value;
    setDiscountAmount(value);
    if (!value.trim()) {
      percentRef.current = "0.00";
      setDiscountPercent("0.00");
      return;
    }
    const amount = cleanDecimal(value);
    if (amount == null) return;
    const nextPercent = percentFromDiscount(subtotal, amount);
    percentRef.current = nextPercent;
    setDiscountPercent(nextPercent);
  }

  function validate() {
    if (!partyId) return `Choose a ${meta.partyLabel.toLowerCase()}.`;
    if (!warehouseId) return "Choose a warehouse.";
    if (!date) return "Choose a date.";
    if (!lines.length) return "Add a line.";
    for (const line of lines) {
      if (line.line_type === "service") {
        if (!line.name.trim()) return "Enter a service name.";
      } else if (!line.product_id) {
        return "Choose a product on every product line.";
      }
      const quantity = cleanDecimal(line.quantity);
      if (quantity == null || Number(quantity) <= 0) return "Quantity must be greater than zero.";
      const rate = cleanDecimal(rateFor(line));
      if (rate == null || Number(rate) < 0) return "Enter a price that is zero or more.";
      if (meta.key === "sale" && line.line_type === "product") {
        const tax = cleanDecimal(line.tax_percent || "0");
        if (tax == null || Number(tax) < 0 || Number(tax) > 100) return "Tax percent must be from 0 to 100.";
      }
    }
    const percent = cleanDecimal(discountPercent || "0");
    if (percent == null || Number(percent) < 0 || Number(percent) > 100) return "Discount percent must be from 0 to 100.";
    const amount = cleanDecimal(discountAmount || "0");
    if (amount == null || Number(amount) < 0) return "Enter a discount amount.";
    if (Number(amount) > Number(subtotal)) return "Discount cannot be more than the invoice total.";
    return "";
  }

  function payload() {
    return {
      date,
      party_id: Number(partyId),
      warehouse_id: Number(warehouseId),
      notes,
      discount_percent: cleanDecimal(discountPercent || "0"),
      discount_amount: cleanDecimal(discountAmount || "0"),
      discount_by: discountBy.current,
      lines: lines.map((line) => {
        const shared = {
          line_type: line.line_type,
          quantity: cleanDecimal(line.quantity),
          rate: cleanDecimal(rateFor(line)),
        };
        if (line.line_type === "service") return { ...shared, name: line.name.trim() };
        const productLine = { ...shared, product_id: Number(line.product_id) };
        if (meta.key === "sale") productLine.tax_percent = cleanDecimal(line.tax_percent || "0");
        return productLine;
      }),
    };
  }

  async function persist(confirmAfter) {
    const problem = validate();
    if (problem) {
      setError(problem);
      return;
    }
    setError("");
    setBusy(true);
    try {
      const saved = id
        ? await api(`${meta.api}${id}/`, { method: "PUT", body: payload() })
        : await api(meta.api, { method: "POST", body: payload() });
      if (!confirmAfter) {
        navigate(`${meta.base}/${saved.id}`, {
          state: {
            flash: saved.status === "confirmed" ? "Saved. Stock and totals are updated." : "Draft saved. Stock has not changed.",
          },
        });
        return;
      }
      try {
        await api(`${meta.api}${saved.id}/confirm/`, { method: "POST" });
        navigate(`${meta.base}/${saved.id}`, { state: { flash: "Confirmed. Stock is updated." } });
      } catch (confirmError) {
        navigate(`${meta.base}/${saved.id}`, {
          state: {
            error: errorText(confirmError),
            shortages: confirmError.payload?.shortages || [],
          },
        });
      }
    } catch (saveError) {
      setError(errorText(saveError));
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <PageHeader
        title={id ? `Edit ${meta.singular.toLowerCase()}` : `New ${meta.singular.toLowerCase()}`}
        actions={<Link className="btn ghost" to={id ? `${meta.base}/${id}` : meta.base}>Back</Link>}
      />
      <Banner>{error}</Banner>
      {booting ? (
        <FormSkeleton />
      ) : (
        <form
          className="invoice-form"
          onSubmit={(event) => {
            event.preventDefault();
            persist(false);
          }}
        >
          <section className="card form-grid invoice-meta">
            <label className="field">
              <span>{meta.partyLabel}</span>
              <select value={partyId} onChange={(event) => setPartyId(event.target.value)}>
                <option value="">Choose</option>
                {parties.map((party) => (
                  <option key={party.id} value={party.id}>{party.name}</option>
                ))}
              </select>
              <Link className="hint" to="/parties">Add a customer or supplier</Link>
            </label>
            <label className="field">
              <span>Warehouse</span>
              <select
                value={warehouseId}
                onChange={(event) => setWarehouseId(event.target.value)}
                disabled={status === "confirmed"}
              >
                <option value="">Choose</option>
                {warehouses.map((warehouse) => (
                  <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>
                ))}
              </select>
              <Link className="hint" to="/warehouses">Manage warehouses</Link>
            </label>
            <label className="field">
              <span>Date</span>
              <input type="date" value={date} onChange={(event) => setDate(event.target.value)} />
            </label>
            <label className="field wide">
              <span>Notes</span>
              <input value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Optional" />
            </label>
          </section>

          <section className="card lines-card">
            <div className={`line-head ${meta.key === "sale" ? "sale" : ""}`}>
              <span>Type</span>
              <span>Name</span>
              <span>Quantity</span>
              <span>Price</span>
              {meta.key === "sale" && <span>Tax %</span>}
              <span className="num">Amount</span>
              <span />
            </div>
            {lines.map((line, index) => {
              const product = line.line_type === "product" ? productFor(line) : null;
              const onHand = product ? Number(product.quantity_on_hand) : null;
              const available = onHand == null ? null : onHand + (heldQty[String(line.product_id)] || 0);
              const requested = Number(line.quantity);
              const short = meta.key === "sale" && product && requested > available + 1e-9;
              const tax = meta.key === "sale" && line.line_type === "product" ? line.tax_percent || "0" : "0";
              const amount = lineAmount(line.quantity, rateFor(line) || "0", tax);
              const finalEach = lineAmount("1", rateFor(line) || "0", tax);
              const qtyUnit = product
                ? (meta.key === "purchase" ? purchaseUnitOf(product) : product.unit)
                : "";
              const factor = product ? unitsPerPurchase(product) : 1;
              const stockFromPurchase = meta.key === "purchase" && product && factor !== 1 && Number(line.quantity) > 0
                ? Number(line.quantity) * factor
                : null;
              return (
                <div className={`line ${meta.key === "sale" ? "sale" : ""} ${short ? "short" : ""}`} key={line.key}>
                  <label className="field">
                    <span className="sr">Type</span>
                    <select value={line.line_type} onChange={(event) => setType(index, event.target.value)}>
                      <option value="product">Product</option>
                      <option value="service">Service</option>
                    </select>
                  </label>
                  <label className="field">
                    <span className="sr">Name</span>
                    {line.line_type === "service" ? (
                      <input
                        value={line.name}
                        placeholder="Service name"
                        onChange={(event) => setLine(index, "name", event.target.value)}
                      />
                    ) : (
                      <ProductPicker
                        products={choicesFor(line)}
                        value={line.product_id}
                        onChange={(productId) => setProduct(index, productId)}
                        inputRef={(node) => { productRefs.current[index] = node; }}
                      />
                    )}
                  </label>
                  <label className="field">
                    <span className="sr">Quantity{qtyUnit ? ` (${qtyUnit})` : ""}</span>
                    <input
                      inputMode="decimal"
                      value={line.quantity}
                      onChange={(event) => setLine(index, "quantity", event.target.value)}
                    />
                    {short && (
                      <small className="hint bad">
                        On hand {qty(available)} {product.unit}
                      </small>
                    )}
                    {stockFromPurchase != null && (
                      <small className="hint">Adds {qty(stockFromPurchase)} {product.unit} to stock</small>
                    )}
                  </label>
                  <label className="field">
                    <span className="sr">Price</span>
                    <input
                      inputMode="decimal"
                      value={line.rate}
                      onChange={(event) => setLine(index, "rate", event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key !== "Enter") return;
                        event.preventDefault();
                        if (index === lines.length - 1) addLine();
                        else productRefs.current[index + 1]?.focus();
                      }}
                    />
                  </label>
                  {meta.key === "sale" && (
                    <label className="field">
                      <span className="sr">Tax percent</span>
                      <input
                        inputMode="decimal"
                        value={line.line_type === "product" ? line.tax_percent : ""}
                        placeholder={line.line_type === "service" ? "—" : "0"}
                        disabled={line.line_type === "service"}
                        onChange={(event) => setLine(index, "tax_percent", event.target.value)}
                      />
                    </label>
                  )}
                  <div className="amount">
                    <strong>{money(amount)}</strong>
                    {meta.key === "sale" && line.line_type === "product" && Number(tax) > 0 && (
                      <small>Final {money(finalEach)}</small>
                    )}
                  </div>
                  <button className="icon-btn" type="button" aria-label="Remove line" onClick={() => removeLine(line.key)} disabled={lines.length === 1}>
                    ×
                  </button>
                </div>
              );
            })}
            <button className="btn ghost" type="button" onClick={addLine}>Add line</button>
            <div className="discount-row">
              <span>Discount</span>
              <label className="discount-field">
                <input
                  inputMode="decimal"
                  aria-label="Discount percent"
                  value={discountPercent}
                  onChange={(event) => changeDiscountPercent(event.target.value)}
                />
                <span>%</span>
              </label>
              <label className="discount-field">
                <input
                  inputMode="decimal"
                  aria-label="Discount amount"
                  value={discountAmount}
                  onChange={(event) => changeDiscountAmount(event.target.value)}
                />
              </label>
            </div>
          </section>

          <footer className="invoice-bar">
            <div>
              {Number(discountAmount) > 0 && <span className="quiet">Subtotal {money(subtotal)}</span>}
              <span>Total</span>
              <strong>{money(payable)}</strong>
            </div>
            <div className="page-actions">
              <button className="btn ghost" type="submit" disabled={busy}>
                {status === "confirmed" ? "Save" : "Save draft"}
              </button>
              {status !== "confirmed" && (
                <button className="btn" type="button" disabled={busy} onClick={() => persist(true)}>
                  {busy ? "Saving…" : meta.confirmLabel}
                </button>
              )}
            </div>
          </footer>
        </form>
      )}
    </div>
  );
}
