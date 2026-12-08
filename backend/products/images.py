import hashlib
import hmac
import re
import uuid
from datetime import datetime, timezone
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_EDGE = 800
WEBP_QUALITY = 70
Image.MAX_IMAGE_PIXELS = 20_000_000
EMPTY_PAYLOAD_HASH = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
KEY_PATTERN = re.compile(r"products/[a-f0-9]{32}\.(?:jpg|png|gif|webp)")


class ImageStorageError(Exception):
    pass


def _setting(name):
    return getattr(settings, name, "").strip()


def _public_base():
    base = _setting("CLOUDFLARE_R2_PUBLIC_URL").rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.query or parsed.fragment:
        return ""
    return base


def _configured():
    account = _setting("CLOUDFLARE_ACCOUNT_ID")
    bucket = _setting("CLOUDFLARE_R2_BUCKET")
    access_key = _setting("CLOUDFLARE_R2_ACCESS_KEY_ID")
    secret_key = _setting("CLOUDFLARE_R2_SECRET_ACCESS_KEY")
    public_base = _public_base()
    if not all((account, bucket, access_key, secret_key, public_base)):
        raise ImageStorageError(
            "Picture storage is not set up. Add the Cloudflare account id, R2 bucket, access key, and public image address, then try again."
        )
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket):
        raise ImageStorageError("The R2 bucket name is not valid.")
    return account, bucket, access_key, secret_key, public_base


def image_id_from_url(url):
    base = _public_base()
    if not base:
        return ""
    parsed_base = urlparse(base)
    parsed = urlparse((url or "").strip())
    if parsed.scheme != "https" or parsed.netloc != parsed_base.netloc:
        return ""
    prefix = parsed_base.path.rstrip("/")
    path = parsed.path
    if prefix:
        if not path.startswith(prefix + "/"):
            return ""
        path = path[len(prefix):]
    key = path.lstrip("/")
    if not KEY_PATTERN.fullmatch(key):
        return ""
    return key


def shrink_image(content):
    sniffed = sniff_image(content)
    if sniffed is None:
        raise ImageStorageError("Use a JPEG, PNG, WebP, or GIF picture.")
    try:
        with Image.open(BytesIO(content)) as source:
            source.seek(0)
            image = ImageOps.exif_transpose(source)
            has_alpha = image.mode in ("RGBA", "LA") or (
                image.mode == "P" and "transparency" in image.info
            )
            image = image.convert("RGBA" if has_alpha else "RGB")
            image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="WEBP", quality=WEBP_QUALITY, method=6)
            shrunk = output.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise ImageStorageError("Use a JPEG, PNG, WebP, or GIF picture.") from exc
    if shrunk and len(shrunk) < len(content) and sniff_image(shrunk):
        return shrunk, "image/webp", "webp"
    return content, sniffed[0], sniffed[1]


def sniff_image(content):
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif", "gif"
    if len(content) >= 12 and content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "image/webp", "webp"
    return None


def _hmac(key, message):
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).digest()


def _signing_key(secret, datestamp, region, service):
    key = _hmac(("AWS4" + secret).encode("utf-8"), datestamp)
    key = _hmac(key, region)
    key = _hmac(key, service)
    return _hmac(key, "aws4_request")


def sign_request(secret, amzdate, region, service, canonical_request):
    datestamp = amzdate[:8]
    scope = f"{datestamp}/{region}/{service}/aws4_request"
    hashed = hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()
    string_to_sign = f"AWS4-HMAC-SHA256\n{amzdate}\n{scope}\n{hashed}"
    key = _signing_key(secret, datestamp, region, service)
    return hmac.new(key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()


def _canonical_uri(bucket, key):
    parts = [quote(bucket, safe="")]
    parts.extend(quote(part, safe="") for part in key.split("/"))
    return "/" + "/".join(parts)


def _authorization(access_key, secret_key, amzdate, canonical_request, signed_headers):
    datestamp = amzdate[:8]
    signature = sign_request(secret_key, amzdate, "auto", "s3", canonical_request)
    scope = f"{datestamp}/auto/s3/aws4_request"
    return (
        "AWS4-HMAC-SHA256 "
        f"Credential={access_key}/{scope}, "
        f"SignedHeaders={signed_headers}, "
        f"Signature={signature}"
    )


def _canonical_request(method, uri, headers, signed_names, payload_hash):
    names = sorted(signed_names)
    canonical_headers = "".join(f"{name}:{headers[name]}\n" for name in names)
    return "\n".join(
        [
            method,
            uri,
            "",
            canonical_headers,
            ";".join(names),
            payload_hash,
        ]
    )


def _s3_request(method, key, body, content_type=""):
    account, bucket, access_key, secret_key, _public = _configured()
    host = f"{account}.r2.cloudflarestorage.com"
    uri = _canonical_uri(bucket, key)
    payload_hash = hashlib.sha256(body).hexdigest()
    amzdate = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    headers = {
        "host": host,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amzdate,
    }
    signed = ["host", "x-amz-content-sha256", "x-amz-date"]
    if content_type:
        headers["content-type"] = content_type
        signed.append("content-type")
    canonical = _canonical_request(method, uri, headers, signed, payload_hash)
    request_headers = {
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amzdate,
        "Authorization": _authorization(access_key, secret_key, amzdate, canonical, ";".join(sorted(signed))),
    }
    if content_type:
        request_headers["Content-Type"] = content_type
    request = Request(
        f"https://{host}{uri}",
        data=body,
        headers=request_headers,
        method=method,
    )
    try:
        with urlopen(request, timeout=30) as response:
            response.read()
    except HTTPError as exc:
        raw = exc.read().decode(errors="replace")
        match = re.search(r"<Message>([^<]+)</Message>", raw)
        message = match.group(1) if match else "Cloudflare could not store the picture."
        raise ImageStorageError(message) from exc
    except (URLError, TimeoutError) as exc:
        raise ImageStorageError("Cloudflare could not store the picture.") from exc


def upload_image(content):
    if not content:
        raise ImageStorageError("Choose a picture.")
    if len(content) > MAX_IMAGE_BYTES:
        raise ImageStorageError("The picture must be 8 MB or smaller.")
    content, content_type, extension = shrink_image(content)
    _account, _bucket, _access, _secret, public_base = _configured()
    key = f"products/{uuid.uuid4().hex}.{extension}"
    _s3_request("PUT", key, content, content_type)
    return {"image_id": key, "image_url": f"{public_base}/{key}"}


def delete_image(image_id):
    if not image_id or not KEY_PATTERN.fullmatch(image_id):
        return
    try:
        _s3_request("DELETE", image_id, b"")
    except ImageStorageError:
        return
