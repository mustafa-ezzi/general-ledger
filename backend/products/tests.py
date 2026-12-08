import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from products.images import sign_request
from products.models import Product

PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02"
    b"\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02"
    b"\xfe\xa7u\x81\xa2\x00\x00\x00\x00IEND\xaeB`\x82"
)
R2 = {
    "CLOUDFLARE_ACCOUNT_ID": "accountid",
    "CLOUDFLARE_R2_BUCKET": "ledger",
    "CLOUDFLARE_R2_ACCESS_KEY_ID": "access",
    "CLOUDFLARE_R2_SECRET_ACCESS_KEY": "secret",
    "CLOUDFLARE_R2_PUBLIC_URL": "https://pub-test.r2.dev",
}
OLD_KEY = "products/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.png"
NEW_KEY = "products/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.png"
OLD_URL = f"https://pub-test.r2.dev/{OLD_KEY}"
NEW_URL = f"https://pub-test.r2.dev/{NEW_KEY}"


class FakeResponse:
    def read(self):
        return b""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class ProductImageTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("keeper", password="secret")
        self.client.force_authenticate(self.user)

    def product(self, **extra):
        payload = {
            "name": "Basmati Rice",
            "unit": "kg",
            "sale_rate": "320.00",
            "purchase_rate": "280.00",
            "opening_quantity": "1",
            "brand": "Habib",
            "size": "5 kg",
        }
        payload.update(extra)
        return self.client.post("/api/products/", payload, format="json")

    def test_s3_signature_matches_the_published_example(self):
        canonical = "\n".join(
            [
                "GET",
                "/test.txt",
                "",
                "host:examplebucket.s3.amazonaws.com",
                "range:bytes=0-9",
                "x-amz-content-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                "x-amz-date:20130524T000000Z",
                "",
                "host;range;x-amz-content-sha256;x-amz-date",
                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            ]
        )
        signature = sign_request(
            "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
            "20130524T000000Z",
            "us-east-1",
            "s3",
            canonical,
        )
        self.assertEqual(signature, "f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")

    @override_settings(**R2)
    def test_brand_size_and_public_image_url_are_stored(self):
        created = self.product(image_url=OLD_URL)
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(created.data["brand"], "Habib")
        self.assertEqual(created.data["size"], "5 kg")
        self.assertEqual(created.data["image_url"], OLD_URL)
        self.assertNotIn("image_id", created.data)
        rejected = self.product(name="Other", image_url="https://example.com/rice.jpg")
        self.assertEqual(rejected.status_code, 400, rejected.content)

    @override_settings(**R2)
    def test_replacing_a_picture_removes_the_previous_object(self):
        created = self.product(image_url=OLD_URL)
        with patch("products.serializers.delete_image") as delete:
            edited = self.client.patch(
                f"/api/products/{created.data['id']}/",
                {"image_url": NEW_URL},
                format="json",
            )
        self.assertEqual(edited.status_code, 200, edited.content)
        self.assertEqual(edited.data["image_url"], NEW_URL)
        delete.assert_called_once_with(OLD_KEY)

    @override_settings(**R2)
    def test_upload_puts_the_picture_in_the_r2_bucket(self):
        picture = SimpleUploadedFile("rice.png", PNG, content_type="image/png")
        fixed = type("UUID", (), {"hex": "abc123abc123abc123abc123abc123ab"})()
        with patch("products.images.urlopen", return_value=FakeResponse()) as opened:
            with patch("products.images.uuid.uuid4", return_value=fixed):
                response = self.client.post("/api/products/images/", {"file": picture}, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        request = opened.call_args.args[0]
        extension = "webp" if request.data != PNG else "png"
        key = f"products/abc123abc123abc123abc123abc123ab.{extension}"
        self.assertEqual(response.data["image_url"], f"https://pub-test.r2.dev/{key}")
        self.assertEqual(request.method, "PUT")
        self.assertEqual(request.full_url, f"https://accountid.r2.cloudflarestorage.com/ledger/{key}")
        self.assertLessEqual(len(request.data), len(PNG))
        self.assertEqual(request.get_header("X-amz-content-sha256"), hashlib.sha256(request.data).hexdigest())
        self.assertTrue(request.get_header("Authorization").startswith("AWS4-HMAC-SHA256 Credential=access/"))

    @override_settings(**R2)
    def test_a_large_picture_is_reduced_before_it_is_stored(self):
        original_file = BytesIO()
        Image.new("RGB", (1800, 1200), (20, 80, 140)).save(original_file, format="JPEG", quality=95)
        original = original_file.getvalue()
        picture = SimpleUploadedFile("photo.jpg", original, content_type="image/jpeg")
        fixed = type("UUID", (), {"hex": "abc123abc123abc123abc123abc123ab"})()
        with patch("products.images.urlopen", return_value=FakeResponse()) as opened:
            with patch("products.images.uuid.uuid4", return_value=fixed):
                response = self.client.post("/api/products/images/", {"file": picture}, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        request = opened.call_args.args[0]
        self.assertLess(len(request.data), len(original) // 5)
        self.assertTrue(request.full_url.endswith(".webp"))
        with Image.open(BytesIO(request.data)) as stored:
            self.assertLessEqual(max(stored.size), 800)

    @override_settings(
        CLOUDFLARE_ACCOUNT_ID="",
        CLOUDFLARE_R2_BUCKET="",
        CLOUDFLARE_R2_ACCESS_KEY_ID="",
        CLOUDFLARE_R2_SECRET_ACCESS_KEY="",
        CLOUDFLARE_R2_PUBLIC_URL="",
    )
    def test_upload_without_r2_settings_is_rejected(self):
        picture = SimpleUploadedFile("rice.png", PNG, content_type="image/png")
        response = self.client.post("/api/products/images/", {"file": picture}, format="multipart")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("not set up", response.data["detail"])

    @override_settings(**R2)
    def test_deleting_a_product_removes_its_picture(self):
        created = self.product(image_url=OLD_URL)
        with patch("inventory.services.delete_image") as delete:
            response = self.client.delete(f"/api/products/{created.data['id']}/")
        self.assertEqual(response.status_code, 204, response.content)
        self.assertFalse(Product.objects.filter(pk=created.data["id"]).exists())
        delete.assert_called_once_with(OLD_KEY)

    @override_settings(**R2)
    def test_a_product_on_an_invoice_keeps_its_picture(self):
        created = self.product(image_url=OLD_URL)
        supplier = self.client.post(
            "/api/parties/",
            {"name": "Habib Wholesale", "party_type": "supplier", "phone": "03001234567"},
            format="json",
        )
        self.assertEqual(supplier.status_code, 201, supplier.content)
        purchase = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-05",
                "party_id": supplier.data["id"],
                "lines": [{"product_id": created.data["id"], "quantity": "1", "rate": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(purchase.status_code, 201, purchase.content)
        with patch("inventory.services.delete_image") as delete:
            response = self.client.delete(f"/api/products/{created.data['id']}/")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertTrue(Product.objects.filter(pk=created.data["id"]).exists())
        delete.assert_not_called()

    def test_upload_rejects_a_file_that_is_not_a_picture(self):
        note = SimpleUploadedFile("notes.txt", b"not a picture", content_type="text/plain")
        response = self.client.post("/api/products/images/", {"file": note}, format="multipart")
        self.assertEqual(response.status_code, 400, response.content)
