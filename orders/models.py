from decimal import Decimal
from django.conf import settings
from django.db import models
from django.urls import reverse
from catalog.models import Product

class Order(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Новый"
        PAID = "paid", "Оплачен"
        SHIPPED = "shipped", "Передан в доставку"
        DONE = "done", "Выполнен"
        CANCELLED = "cancelled", "Отменён"

    ALLOWED_TRANSITIONS = {
        Status.NEW: {Status.PAID, Status.CANCELLED},
        Status.PAID: {Status.SHIPPED, Status.CANCELLED},
        Status.SHIPPED: {Status.DONE},
        Status.DONE: set(),
        Status.CANCELLED: set(),
    }

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Покупатель",
        on_delete=models.PROTECT,
        related_name="orders",
    )
    status = models.CharField(
        "Статус", max_length=20, choices=Status.choices, default=Status.NEW
    )
    full_name = models.CharField("Получатель", max_length=150)
    phone = models.CharField("Телефон", max_length=30)
    address = models.CharField("Адрес доставки", max_length=300)
    comment = models.TextField("Комментарий", blank=True)
    total = models.DecimalField("Сумма, ₽", max_digits=12, decimal_places=2)
    created_at = models.DateTimeField("Оформлен", auto_now_add=True)
    updated_at = models.DateTimeField("Изменён", auto_now=True)

    class Meta:
        verbose_name = "заказ"
        verbose_name_plural = "заказы"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Заказ №{self.pk}"

    def get_absolute_url(self):
        return reverse("orders:detail", args=[self.pk])

    def can_transition_to(self, new_status):
        return new_status == self.status or new_status in self.ALLOWED_TRANSITIONS[self.status]

class OrderItem(models.Model):
    order = models.ForeignKey(
        Order, verbose_name="Заказ", on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        Product, verbose_name="Товар", on_delete=models.PROTECT, related_name="order_items"
    )
    product_name = models.CharField("Название на момент заказа", max_length=200)
    price = models.DecimalField("Цена на момент заказа, ₽", max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField("Количество")

    class Meta:
        verbose_name = "позиция заказа"
        verbose_name_plural = "позиции заказа"

    def __str__(self):
        return f"{self.product_name} × {self.quantity}"

    @property
    def line_total(self):
        return self.price * self.quantity
