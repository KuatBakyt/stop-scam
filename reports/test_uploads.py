import io
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from accounts.models import User
from catalog.models import Category

from .models import Evidence, Report
from .uploads import MAX_BYTES, UploadError, clean_upload, sniff_mime, validate_uploads

PASSWORD = "very-long-password-1"


def jpeg_with_exif(size=(40, 40)):
    image = Image.new("RGB", size, (200, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraMake"
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def upload(name, content):
    return SimpleUploadedFile(name, content, content_type="application/octet-stream")


class SniffTests(TestCase):
    def test_detects_allowed_types(self):
        self.assertEqual(sniff_mime(b"\xff\xd8\xff\xe0rest"), "image/jpeg")
        self.assertEqual(sniff_mime(b"\x89PNG\r\n\x1a\nrest"), "image/png")
        self.assertEqual(sniff_mime(b"%PDF-1.7 rest"), "application/pdf")

    def test_rejects_other_content(self):
        self.assertIsNone(sniff_mime(b"<html>not allowed</html>"))


class CleanUploadTests(TestCase):
    def test_exif_is_removed_from_jpeg(self):
        original = jpeg_with_exif()
        self.assertIn(b"SecretCameraMake", original)

        cleaned = clean_upload(upload("photo.jpg", original))

        self.assertEqual(cleaned.mime_type, "image/jpeg")
        self.assertNotIn(b"SecretCameraMake", cleaned.content)
        self.assertEqual(len(cleaned.sha256), 64)

    def test_disguised_text_file_is_rejected(self):
        with self.assertRaises(UploadError):
            clean_upload(upload("evidence.jpg", b"just text, not an image"))

    def test_broken_image_with_valid_magic_is_rejected(self):
        with self.assertRaises(UploadError):
            clean_upload(upload("broken.jpg", b"\xff\xd8\xff\xe0 not really a jpeg"))

    def test_pdf_is_accepted_as_is(self):
        pdf = b"%PDF-1.4\n%test\n"
        cleaned = clean_upload(upload("receipt.pdf", pdf))
        self.assertEqual(cleaned.mime_type, "application/pdf")
        self.assertEqual(cleaned.content, pdf)

    def test_oversized_file_is_rejected(self):
        with self.assertRaises(UploadError):
            clean_upload(upload("big.pdf", b"%PDF-" + b"0" * (MAX_BYTES + 1)))

    def test_too_many_files_is_rejected(self):
        files = [upload(f"{i}.pdf", b"%PDF-1.4\n") for i in range(6)]
        cleaned, errors = validate_uploads(files)
        self.assertEqual(cleaned, [])
        self.assertTrue(errors)


class NewReportWithEvidenceTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        self.settings_override = override_settings(PRIVATE_MEDIA_ROOT=Path(self.media), EVIDENCE_RETENTION_DAYS=180)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.user = User.objects.create_user(email="sender@example.kz", password=PASSWORD, is_email_verified=True)
        self.category = Category.objects.get(code="fake_shop")

    def post_report(self, files):
        self.client.force_login(self.user)
        data = {
            "identifier": "example.kz",
            "category": self.category.pk,
            "description": "Оплатил заказ, товар не пришёл.",
            "confirm_rights": "on",
            "accept_rules": "on",
            "evidence": files,
        }
        return self.client.post(reverse("report-new"), data)

    def test_valid_file_is_stored_privately_and_linked(self):
        response = self.post_report([upload("photo.jpg", jpeg_with_exif())])
        self.assertEqual(response.status_code, 302)

        evidence = Evidence.objects.get()
        self.assertEqual(evidence.mime_type, "image/jpeg")
        self.assertTrue((Path(self.media) / evidence.storage_key).exists())
        self.assertTrue(evidence.report.evidence.exists())
        self.assertGreater(evidence.delete_after, timezone.now() + timedelta(days=170))

    def test_invalid_file_creates_no_report(self):
        response = self.post_report([upload("fake.jpg", b"not an image")])
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Report.objects.exists())
        self.assertFalse(Evidence.objects.exists())

    def test_uploaded_files_are_not_public(self):
        self.post_report([upload("receipt.pdf", b"%PDF-1.4\n")])
        evidence = Evidence.objects.get()
        response = self.client.get(f"/media/{evidence.storage_key}")
        self.assertEqual(response.status_code, 404)
