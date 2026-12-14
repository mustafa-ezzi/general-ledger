import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api";
import { Banner, PageHeader } from "../components/Ui";

export default function WhatsApp() {
  const [status, setStatus] = useState(null);
  const [qrcode, setQrcode] = useState("");
  const [error, setError] = useState("");
  const [flash, setFlash] = useState("");
  const [busy, setBusy] = useState(false);
  const [qrBusy, setQrBusy] = useState(false);
  const connectedRef = useRef(false);

  async function refreshStatus() {
    const data = await api("/whatsapp/status/");
    setStatus(data);
    connectedRef.current = Boolean(data.connected);
    return data;
  }

  async function refreshQr() {
    setQrBusy(true);
    try {
      const data = await api("/whatsapp/qr/");
      setQrcode(data.qrcode || "");
      setStatus((current) => ({
        ...(current || {}),
        configured: true,
        connected: Boolean(data.connected),
        state: data.state,
        phone: data.phone || "",
        phone_display: data.phone_display || "",
      }));
      connectedRef.current = Boolean(data.connected);
      if (data.connected) setFlash("WhatsApp connected.");
      return data;
    } finally {
      setQrBusy(false);
    }
  }

  useEffect(() => {
    let live = true;
    refreshStatus()
      .then((data) => {
        if (!live) return;
        setError("");
        if (data.configured && !data.connected) {
          return refreshQr().catch((err) => {
            if (live) setError(errorText(err));
          });
        }
      })
      .catch((err) => {
        if (live) setError(errorText(err));
      });
    return () => {
      live = false;
    };
  }, []);

  // Poll connection state only. Do NOT regenerate QR here — that cancels the scan.
  useEffect(() => {
    if (!status?.configured || status.connected) return undefined;
    const timer = setInterval(() => {
      refreshStatus()
        .then((data) => {
          if (data.connected) {
            setQrcode("");
            setFlash("WhatsApp connected.");
          }
        })
        .catch(() => {});
    }, 3000);
    return () => clearInterval(timer);
  }, [status?.configured, status?.connected]);

  async function onNewQr() {
    setBusy(true);
    setError("");
    setFlash("");
    try {
      await refreshQr();
      setFlash("New QR ready. Scan it now before it expires.");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function onDisconnect() {
    setBusy(true);
    setError("");
    setFlash("");
    try {
      const data = await api("/whatsapp/disconnect/", { method: "POST" });
      setStatus((current) => ({
        ...(current || {}),
        ...data,
        configured: true,
        connected: false,
        phone: "",
        phone_display: "",
      }));
      connectedRef.current = false;
      setFlash("Disconnected. Scan a new QR to reconnect.");
      await refreshQr();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  const connected = Boolean(status?.connected);
  const configured = status == null ? true : Boolean(status.configured);

  return (
    <div className="page">
      <PageHeader title="WhatsApp" />
      <Banner tone="ok">{flash}</Banner>
      <Banner>{error}</Banner>

      <div className="whatsapp-layout">
        <div className="card">
          <h2>Connection</h2>
          {!configured && (
            <p className="hint">
              Evolution API is not configured on the server. Deploy Evolution on Railway and set
              {" "}
              <code>EVOLUTION_API_URL</code>
              {" "}
              and
              {" "}
              <code>EVOLUTION_API_KEY</code>
              {" "}
              on the backend. See
              {" "}
              <code>railway.whatsapp.env</code>
              .
            </p>
          )}
          {configured && (
            <>
              <p>
                Status:{" "}
                <strong className={connected ? "good-text" : ""}>
                  {connected ? "Connected" : (status?.state || "Waiting")}
                </strong>
              </p>
              {connected && (
                <p>
                  Connected number:{" "}
                  <strong>{status?.phone_display || status?.phone || "Linked (number unavailable)"}</strong>
                </p>
              )}
              <p className="hint">
                Keep this page open. On your phone open WhatsApp → Linked devices → Link a device,
                then scan the QR once. Do not keep requesting a new QR while scanning.
              </p>
              <div className="form-actions">
                {!connected && (
                  <button className="btn" type="button" disabled={busy || qrBusy} onClick={onNewQr}>
                    {qrBusy ? "Loading QR…" : "New QR"}
                  </button>
                )}
                {connected && (
                  <button className="btn ghost" type="button" disabled={busy} onClick={onDisconnect}>
                    Disconnect
                  </button>
                )}
              </div>
            </>
          )}
        </div>

        <div className="card whatsapp-qr-card">
          <h2>QR code</h2>
          {connected && <p className="hint">Already linked. No QR needed.</p>}
          {!connected && configured && qrcode && (
            <img className="whatsapp-qr" src={qrcode} alt="WhatsApp QR code" />
          )}
          {!connected && configured && !qrcode && (
            <p className="hint">{qrBusy ? "Loading QR…" : "Click New QR to generate a code."}</p>
          )}
          {!configured && <p className="hint">Configure Evolution API first.</p>}
        </div>
      </div>

      <p className="hint" style={{ marginTop: "0.75rem" }}>
        Need help? Open <Link to="/parties">Parties</Link> and make sure phone numbers are saved before sending.
      </p>
    </div>
  );
}
