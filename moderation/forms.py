from django import forms

from reports.models import ModerationAction


class ModerationForm(forms.Form):
    action = forms.ChoiceField(
        label="Решение",
        choices=[("", "Выберите действие")] + list(ModerationAction.Action.choices),
    )
    reason = forms.CharField(
        label="Причина (обязательна для отклонения, скрытия, запроса уточнения и решения по оспариванию)",
        required=False,
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
