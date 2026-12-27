from django import forms


class DisputeForm(forms.Form):
    statement = forms.CharField(
        label="Почему сообщение неверно или касается другого сайта",
        min_length=20,
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="От 20 до 2000 символов.",
    )
