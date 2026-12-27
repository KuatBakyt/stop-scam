import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image

from .uploads import MAX_BYTES, UploadError, clean_upload, sniff_mime, validate_uploads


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
