import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api";
import { Banner, PageHeader } from "../components/Ui";

export default function WhatsApp() {
  const [status, setStatus] = useState(null);
  const [qrcode, setQrcode] = useState("");
  const [error, setError] = useState("");
  const [flash, setFlash] = useState("");
  const [busy, setBusy] = useState(false);

  async function refreshStatus() {
    const data = await api("/whatsapp/status/");
    setStatus(data);
    return data;
  }

  async function refreshQr() {
    const data = await api("/whatsapp/qr/");
    setQrcode(data.qrcode || "");
    setStatus((current) => ({
      ...(current || {}),
      configured: true,
      connected: Boolean(data.connected),
      state: data.state,
    }));
    return data;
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

  useEffect(() => {
    if (!status?.configured || status.connected) return undefined;
    const timer = setInterval(() => {
      refreshStatus()
        .then((data) => {
          if (data.connected) {
            setQrcode("");
            setFlash("WhatsApp connected.");
            return null;
          }
          return refreshQr();
        })
        .catch(() => {});
    }, 4000);
    return () => clearInterval(timer);
  }, [status?.configured, status?.connected]);

  async function onDisconnect() {
    setBusy(true);
    setError("");
    setFlash("");
    try {
      const data = await api("/whatsapp/disconnect/", { method: "POST" });
      setStatus((current) => ({ ...(current || {}), ...data, configured: true, connected: false }));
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
              <p className="hint">
                Scan the QR with the business phone: WhatsApp → Linked devices → Link a device.
                After it connects, open any invoice and use Send WhatsApp. The party must have a phone number.
              </p>
              {connected && (
                <div className="form-actions">
                  <button className="btn ghost" type="button" disabled={busy} onClick={onDisconnect}>
                    Disconnect
                  </button>
                </div>
              )}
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
            <p className="hint">Loading QR…</p>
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
