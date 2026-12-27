from django.db import models


class Category(models.Model):
    id = models.SmallAutoField(primary_key=True)
    code = models.CharField(max_length=32, unique=True)
    name_ru = models.CharField(max_length=120)
    name_kk = models.CharField(max_length=120, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.SmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name_plural = "категории"

    def __str__(self):
        return self.name_ru
