import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api, errorText } from "../api";
import { Banner, BillSkeleton, Modal, PageHeader, StatusPill } from "../components/Ui";
import {
  BRAND_ADDRESS,
  BRAND_CELL,
  BRAND_DISPLAY,
  BRAND_EMAIL,
  BRAND_LINE,
  BRAND_PRODUCTS,
  BRAND_SHORT,
  BRAND_WHATSAPP,
} from "../brand";
import { formatDate, lineAmount, money, qty } from "../format";
import { invoiceKinds } from "../invoiceKind";

export default function InvoiceDetail({ kind, variant = "invoice" }) {
  const meta = invoiceKinds[kind];
  const challan = variant === "challan" && meta.key === "sale";
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [invoice, setInvoice] = useState(null);
  const [error, setError] = useState(location.state?.error || "");
  const [shortages, setShortages] = useState(location.state?.shortages || []);
  const [flash, setFlash] = useState(location.state?.flash || "");
  const [missing, setMissing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [askDelete, setAskDelete] = useState(false);
  const [whatsappOk, setWhatsappOk] = useState(false);

  useEffect(() => {
    let live = true;
    api(`${meta.api}${id}/`)
      .then((data) => {
        if (live) setInvoice(data);
      })
      .catch((err) => {
        if (!live) return;
        if (err.status === 404) setMissing(true);
        else setError(errorText(err));
      });
    api("/whatsapp/status/")
      .then((data) => {
        if (live) setWhatsappOk(Boolean(data.configured && data.connected));
      })
      .catch(() => {
        if (live) setWhatsappOk(false);
      });
    return () => {
      live = false;
    };
  }, [id, meta.api]);

  async function sendWhatsApp() {
    if (!invoice) return;
    setBusy(true);
    setError("");
    setFlash("");
    try {
      await api("/whatsapp/send-invoice/", {
        method: "POST",
        body: { invoice_kind: meta.key, invoice_id: invoice.id },
      });
      setFlash("Invoice sent on WhatsApp.");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function confirmInvoice() {
    setBusy(true);
    setError("");
    setShortages([]);
    try {
      const updated = await api(`${meta.api}${id}/confirm/`, { method: "POST" });
      setInvoice(updated);
      setFlash("Confirmed. Stock is updated.");
    } catch (err) {
      setError(errorText(err));
      setShortages(err.payload?.shortages || []);
      setFlash("");
    } finally {
      setBusy(false);
    }
  }

  async function deleteDraft() {
    setBusy(true);
    try {
      await api(`${meta.api}${id}/`, { method: "DELETE" });
      navigate(meta.base);
    } catch (err) {
      setError(errorText(err));
      setAskDelete(false);
      setBusy(false);
    }
  }

  if (missing) {
    return (
      <div className="page">
        <PageHeader title={challan ? "Challan not found" : "Invoice not found"} />
        <Link className="btn ghost" to={meta.base}>Back to the list</Link>
      </div>
    );
  }

  return (
    <div className="page narrow">
      <PageHeader
        title={invoice ? (challan ? `Challan · ${invoice.number}` : invoice.number) : challan ? "Challan" : "Invoice"}
        actions={
          invoice && (
            <>
              <Link className="btn ghost" to={meta.base}>Back to invoices</Link>
              <button className="btn ghost" type="button" onClick={() => window.print()}>Print</button>
              {!challan && (
                <button
                  className="btn ghost"
                  type="button"
                  disabled={busy || !invoice.party_phone || !whatsappOk}
                  title={
                    !invoice.party_phone
                      ? "Add a phone number on this party first"
                      : !whatsappOk
                        ? "Connect WhatsApp in the sidebar first"
                        : "Send invoice PDF on WhatsApp"
                  }
                  onClick={sendWhatsApp}
                >
                  Send WhatsApp
                </button>
              )}
              {meta.key === "sale" && !challan && (
                <Link className="btn ghost" to={`/sales/${invoice.id}/challan`}>Challan</Link>
              )}
              {challan && (
                <Link className="btn ghost" to={`/sales/${invoice.id}`}>Invoice</Link>
              )}
              {!challan && invoice.status !== "cancelled" && (
                <Link className="btn ghost" to={`${meta.base}/${invoice.id}/edit`}>Edit</Link>
              )}
              {!challan && invoice.status === "draft" && (
                <button className="btn" type="button" disabled={busy} onClick={confirmInvoice}>{meta.confirmLabel}</button>
              )}
              {!challan && (
                <button className="btn danger" type="button" disabled={busy} onClick={() => setAskDelete(true)}>Delete</button>
              )}
            </>
          )
        }
      />
      <div className="no-print">
        <Banner tone="ok">{flash}</Banner>
        {(error || shortages.length > 0) && (
          <Banner>
            {error}
            {shortages.length > 0 && (
              <ul>
                {shortages.map((item) => (
                  <li key={item.product_id}>
                    {item.name}: available {qty(item.available)}, requested {qty(item.requested)}
                  </li>
                ))}
              </ul>
            )}
          </Banner>
        )}
      </div>
      {!invoice && !missing && <BillSkeleton />}
      {invoice && (
        <article className={`bill ${invoice.status} ${challan ? "challan" : ""}`}>
          {invoice.status === "cancelled" && <div className="stamp">Cancelled</div>}
          <header className="bill-letterhead">
            <div className="bill-ms-mark" aria-hidden="true">
              <span>{BRAND_SHORT}</span>
            </div>
            <div className="bill-letterhead-copy">
              <p className="bill-doc-type">
                {challan ? "DELIVERY CHALLAN" : meta.key === "purchase" ? "PURCHASE INVOICE" : "BILL/CASH MEMO"}
              </p>
              <p className="bill-trade-name">{BRAND_DISPLAY}</p>
              <p className="bill-trade-line">
                <span className="bill-rule" aria-hidden="true" />
                <span>{BRAND_LINE}</span>
                <span className="bill-rule" aria-hidden="true" />
              </p>
              <p className="bill-products">{BRAND_PRODUCTS}</p>
              <p className="bill-contact">{BRAND_ADDRESS}</p>
            </div>
            <div className="bill-letterhead-meta no-print">
              <StatusPill status={invoice.status} />
            </div>
          </header>

          <section className="bill-info">
            <div className="bill-info-block">
              <span>{meta.key === "purchase" ? "Supplier" : challan ? "Deliver to" : "Billed to"}</span>
              <strong>{invoice.party_name}</strong>
              {invoice.party_phone && <p>{invoice.party_phone}</p>}
              {invoice.party_address && <p>{invoice.party_address}</p>}
            </div>
            <div className="bill-info-block right">
              <div className="bill-info-line">
                <span>{challan ? "Challan no." : "Invoice no."}</span>
                <b>{invoice.number}</b>
              </div>
              <div className="bill-info-line">
                <span>Date</span>
                <b>{formatDate(invoice.date)}</b>
              </div>
              {invoice.warehouse_name && (
                <div className="bill-info-line">
                  <span>Warehouse</span>
                  <b>{invoice.warehouse_name}</b>
                </div>
              )}
              {!challan && (
                <div className="bill-info-line">
                  <span>Status</span>
                  <b className="cap">{invoice.status}</b>
                </div>
              )}
            </div>
          </section>

          <table className={`bill-items ${challan ? "challan-items" : ""}`}>
            <thead>
              <tr>
                <th className="col-no">#</th>
                <th>Description</th>
                <th className="num">Qty</th>
                {!challan && <th className="num">Unit price</th>}
                {!challan && <th className="num">Amount</th>}
              </tr>
            </thead>
            <tbody>
              {invoice.lines.map((line, index) => (
                <tr key={line.id}>
                  <td className="col-no">{index + 1}</td>
                  <td>
                    <strong>{line.product_name}</strong>
                    <p className="hint">{line.line_type === "service" ? "Service" : line.sku}</p>
                  </td>
                  <td className="num">{qty(line.quantity)} {line.unit}</td>
                  {!challan && (
                    <td className="num">
                      {money(
                        meta.key === "sale" && line.line_type !== "service"
                          ? lineAmount("1", line.rate, line.tax_percent || "0")
                          : line.rate
                      )}
                    </td>
                  )}
                  {!challan && <td className="num">{money(line.amount)}</td>}
                </tr>
              ))}
            </tbody>
          </table>

          {!challan && (
            <div className="bill-foot">
              <div className="bill-notes">
                {invoice.notes && (
                  <>
                    <span>Notes</span>
                    <p>{invoice.notes}</p>
                  </>
                )}
              </div>
              <div className="bill-summary">
                {Number(invoice.discount_amount) > 0 && (
                  <>
                    <div className="row">
                      <span>Subtotal</span>
                      <b>{money(invoice.subtotal)}</b>
                    </div>
                    <div className="row">
                      <span>Discount ({qty(invoice.discount_percent)}%)</span>
                      <b>−{money(invoice.discount_amount)}</b>
                    </div>
                  </>
                )}
                <div className="row grand">
                  <span>Total</span>
                  <strong>{money(invoice.total)}</strong>
                </div>
              </div>
            </div>
          )}

          {challan && invoice.notes && (
            <div className="bill-notes challan-notes">
              <span>Notes</span>
              <p>{invoice.notes}</p>
            </div>
          )}

          <p className="bill-thanks">{challan ? "Goods received in good condition." : "Thank you for your business."}</p>
          {challan && (
            <div className="challan-signs">
              <div>
                <span>Prepared by</span>
                <p />
              </div>
              <div>
                <span>Received by</span>
                <p />
              </div>
            </div>
          )}
          <footer className="bill-footer">
            <span><b>Cell:</b> {BRAND_CELL}</span>
            <span><b>WhatsApp:</b> {BRAND_WHATSAPP}</span>
            <span><b>Email:</b> {BRAND_EMAIL}</span>
          </footer>
        </article>
      )}
      {askDelete && (
        <Modal title={`Delete ${invoice.number}?`} onClose={() => setAskDelete(false)}>
          <p>
            {invoice.status === "confirmed"
              ? meta.key === "purchase"
                ? "The quantities on this invoice will come out of stock."
                : "The quantities on this invoice will go back into stock."
              : "Stock will not change."}
          </p>
          <div className="form-actions">
            <button className="btn ghost" type="button" onClick={() => setAskDelete(false)}>Keep it</button>
            <button className="btn danger" type="button" disabled={busy} onClick={deleteDraft}>Delete</button>
          </div>
        </Modal>
      )}
    </div>
  );
}
