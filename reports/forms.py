from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from catalog.models import Category
from search.models import IdentifierType
from search.normalization import InvalidDomain, detect_type, normalize_domain

from .sensitive import SENSITIVE_LABELS, find_sensitive_data


class ReportForm(forms.Form):
    identifier = forms.CharField(
        label="Адрес сайта",
        max_length=255,
        help_text="Например: example.kz. Пока принимаем сообщения только о сайтах.",
        widget=forms.TextInput(attrs={"autocomplete": "off", "autocapitalize": "off", "spellcheck": "false"}),
    )
    category = forms.ModelChoiceField(
        label="Категория",
        queryset=Category.objects.filter(is_active=True),
        empty_label="Выберите категорию",
    )
    description = forms.CharField(
        label="Что произошло",
        min_length=10,
        max_length=2000,
        help_text="От 10 до 2000 символов. Не указывайте ИИН, номера карт и другие личные данные.",
        widget=forms.Textarea(attrs={"rows": 6}),
    )
    event_date = forms.DateField(
        label="Дата события (необязательно)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    loss_amount = forms.DecimalField(
        label="Сумма ущерба, тенге (необязательно)",
        required=False,
        min_value=0,
        max_digits=14,
        decimal_places=2,
        help_text="Только сумма. Реквизиты счетов и карт указывать нельзя.",
    )
    confirm_rights = forms.BooleanField(
        label="Я описываю свой опыт и не публикую чужие личные данные",
        error_messages={"required": "Подтвердите это, чтобы отправить сообщение."},
    )
    accept_rules = forms.BooleanField(
        label="Я согласен с правилами публикации",
        error_messages={"required": "Нужно принять правила, чтобы отправить сообщение."},
    )

    def clean_identifier(self):
        value = self.cleaned_data["identifier"].strip()
        identifier_type = detect_type(value)
        if identifier_type == IdentifierType.DOMAIN:
            return normalize_domain(value)
        if identifier_type in (IdentifierType.PHONE, IdentifierType.USERNAME, IdentifierType.EMAIL):
            raise ValidationError(
                "Сообщения о телефонах, username и email пока не принимаются. Укажите адрес сайта."
            )
        raise ValidationError("Введите адрес сайта, например example.kz.")

    def clean_description(self):
        value = self.cleaned_data["description"].strip()
        found = find_sensitive_data(value)
        if found:
            names = ", ".join(SENSITIVE_LABELS[item] for item in found)
            raise ValidationError(f"Уберите из текста: {names}. Такие данные нельзя указывать.")
        return value

    def clean_event_date(self):
        event_date = self.cleaned_data["event_date"]
        if event_date and event_date > timezone.localdate():
            raise ValidationError("Дата события не может быть в будущем.")
        return event_date
