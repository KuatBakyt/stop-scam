from django.test import TestCase

from .sensitive import find_sensitive_data


class SensitiveDataTests(TestCase):
    def test_detects_iin(self):
        self.assertEqual(find_sensitive_data("ИИН 900101300123, звонили"), ["iin"])

    def test_detects_card_number_with_spaces(self):
        self.assertEqual(find_sensitive_data("Карта 4111 1111 1111 1111"), ["card"])

    def test_ignores_ordinary_numbers(self):
        self.assertEqual(find_sensitive_data("Заказ 12345, сумма 45000 тенге"), [])

    def test_ignores_card_like_number_that_fails_luhn(self):
        self.assertEqual(find_sensitive_data("Номер 4111 1111 1111 1112"), [])
