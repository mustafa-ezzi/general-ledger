import base64
import json
import os
import urllib.error
import urllib.request


class EvolutionError(Exception):
    def __init__(self, detail, status=0):
        self.detail = detail
        self.status = status
        super().__init__(detail)


def evolution_configured():
    return bool(os.environ.get("EVOLUTION_API_URL", "").strip() and os.environ.get("EVOLUTION_API_KEY", "").strip())


def instance_name():
    return (os.environ.get("EVOLUTION_INSTANCE") or "mufaddal").strip() or "mufaddal"


class EvolutionClient:
    def __init__(self, base_url=None, api_key=None, instance=None):
        self.base_url = (base_url or os.environ.get("EVOLUTION_API_URL") or "").rstrip("/")
        self.api_key = (api_key or os.environ.get("EVOLUTION_API_KEY") or "").strip()
        self.instance = (instance or instance_name()).strip()
        if not self.base_url or not self.api_key:
            raise EvolutionError("WhatsApp is not configured. Set EVOLUTION_API_URL and EVOLUTION_API_KEY.")

    def _request(self, method, path, body=None, timeout=60):
        url = f"{self.base_url}{path}"
        data = None
        headers = {
            "apikey": self.api_key,
            "Accept": "application/json",
        }
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8") or "{}"
                try:
                    return json.loads(raw)
                except json.JSONDecodeError:
                    return {"raw": raw}
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            detail = raw
            try:
                payload = json.loads(raw)
                detail = (
                    payload.get("message")
                    or payload.get("error")
                    or payload.get("response")
                    or payload.get("detail")
                    or raw
                )
                if isinstance(detail, (list, dict)):
                    detail = json.dumps(detail)
            except json.JSONDecodeError:
                pass
            raise EvolutionError(str(detail)[:500] or f"Evolution HTTP {exc.code}", status=exc.code) from exc
        except urllib.error.URLError as exc:
            raise EvolutionError(f"Cannot reach Evolution API: {exc.reason}") from exc

    def fetch_instances(self):
        data = self._request("GET", "/instance/fetchInstances")
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("instance", "instances", "data"):
                if isinstance(data.get(key), list):
                    return data[key]
        return []

    def instance_exists(self):
        name = self.instance.lower()
        for row in self.fetch_instances():
            if not isinstance(row, dict):
                continue
            inst = row.get("instance") if isinstance(row.get("instance"), dict) else row
            candidate = (
                (inst or {}).get("instanceName")
                or (inst or {}).get("name")
                or row.get("instanceName")
                or row.get("name")
                or ""
            )
            if str(candidate).lower() == name:
                return True
        return False

    def create_instance(self):
        return self._request(
            "POST",
            "/instance/create",
            {
                "instanceName": self.instance,
                "integration": "WHATSAPP-BAILEYS",
                "qrcode": True,
            },
        )

    def ensure_instance(self):
        if not self.instance_exists():
            return self.create_instance()
        return None

    def connection_state(self):
        data = self._request("GET", f"/instance/connectionState/{self.instance}")
        state = ""
        if isinstance(data, dict):
            nested = data.get("instance") if isinstance(data.get("instance"), dict) else data
            state = (
                (nested or {}).get("state")
                or data.get("state")
                or ((data.get("instance") or {}) if isinstance(data.get("instance"), dict) else {}).get("state")
                or ""
            )
        return str(state or "").lower()

    @staticmethod
    def _jid_to_phone(value):
        if not isinstance(value, str) or not value.strip():
            return ""
        user = value.split("@", 1)[0]
        user = user.split(":", 1)[0]
        digits = "".join(ch for ch in user if ch.isdigit())
        if len(digits) < 9 or digits.endswith("000000"):
            return ""
        return digits

    def connected_phone(self):
        """Return digits-only owner number from fetchInstances, or empty string."""
        name = self.instance.lower()
        for row in self.fetch_instances():
            if not isinstance(row, dict):
                continue
            nested = row.get("instance") if isinstance(row.get("instance"), dict) else {}
            candidate = (
                row.get("instanceName")
                or row.get("name")
                or (nested or {}).get("instanceName")
                or (nested or {}).get("name")
                or ""
            )
            if str(candidate).lower() != name:
                continue
            for key in ("ownerJid", "owner", "wuid", "wid", "number"):
                phone = self._jid_to_phone(row.get(key) or (nested or {}).get(key) or "")
                if phone:
                    return phone
        return ""

    def connect_qr(self):
        data = self._request("GET", f"/instance/connect/{self.instance}")
        qrcode = ""
        if isinstance(data, dict):
            qrcode = data.get("base64") or ""
            nested = data.get("qrcode")
            if not qrcode and isinstance(nested, dict):
                qrcode = nested.get("base64") or nested.get("code") or ""
            elif not qrcode and isinstance(nested, str):
                qrcode = nested
        if isinstance(qrcode, str) and qrcode and not qrcode.startswith("data:"):
            qrcode = f"data:image/png;base64,{qrcode}"
        return {"raw": data, "qrcode": qrcode or ""}

    def restart(self):
        try:
            return self._request("POST", f"/instance/restart/{self.instance}", {})
        except EvolutionError as exc:
            if exc.status in (404, 400):
                return {"detail": "restart skipped"}
            raise

    def logout(self):
        try:
            return self._request("DELETE", f"/instance/logout/{self.instance}")
        except EvolutionError as exc:
            if exc.status == 404:
                return {"detail": "already disconnected"}
            raise

    def send_document(self, *, number, pdf_bytes, file_name, caption):
        media = base64.b64encode(pdf_bytes).decode("ascii")
        return self._request(
            "POST",
            f"/message/sendMedia/{self.instance}",
            {
                "number": number,
                "mediatype": "document",
                "mimetype": "application/pdf",
                "media": media,
                "fileName": file_name,
                "caption": caption,
            },
            timeout=120,
        )
