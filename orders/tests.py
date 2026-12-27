from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse
from catalog.models import Category, Product
from .models import Order
from .services import OrderError, create_order

User = get_user_model()

class OrdersTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.buyer = User.objects.create_user("buyer", password="test-pass-123")
        cls.other = User.objects.create_user("other", password="test-pass-123")
        cls.manager = User.objects.create_user("manager", password="test-pass-123")
        group = Group.objects.create(name="Менеджеры")
        group.permissions.add(
            Permission.objects.get(codename="view_order"),
            Permission.objects.get(codename="change_order"),
        )
        cls.manager.groups.add(group)
        category = Category.objects.create(name="Накопители", slug="storage")
        cls.product = Product.objects.create(
            category=category,
            name="SSD 1 ТБ",
            slug="ssd-1tb",
            price=Decimal("7500"),
            stock=5,
        )

    def test_create_order_decreases_stock_and_snapshots_price(self):
        order = create_order(
            user=self.buyer,
            cart_items={str(self.product.pk): 2},
            full_name="Иван Иванов",
            phone="+79990001122",
            address="ул. Ленина, 1",
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(order.total, Decimal("15000"))
        self.product.price = Decimal("9999")
        self.product.save()
        item = order.items.get()
        self.assertEqual(item.price, Decimal("7500"))

    def test_create_order_fails_when_not_enough_stock(self):
        with self.assertRaises(OrderError):
            create_order(
                user=self.buyer,
                cart_items={str(self.product.pk): 10},
                full_name="Иван Иванов",
                phone="+79990001122",
                address="ул. Ленина, 1",
            )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)
        self.assertEqual(Order.objects.count(), 0)

    def test_cart_add_and_remove(self):
        self.client.post(reverse("cart:add", args=[self.product.pk]), {"quantity": 2})
        response = self.client.get(reverse("cart:detail"))
        self.assertContains(response, self.product.name)
        self.client.post(reverse("cart:remove", args=[self.product.pk]))
        response = self.client.get(reverse("cart:detail"))
        self.assertContains(response, "Корзина пуста.")

    def test_checkout_requires_login(self):
        response = self.client.get(reverse("orders:create"))
        self.assertRedirects(
            response, f"{reverse('accounts:login')}?next={reverse('orders:create')}"
        )

    def test_buyer_cannot_open_foreign_order(self):
        order = create_order(
            user=self.buyer,
            cart_items={str(self.product.pk): 1},
            full_name="Иван Иванов",
            phone="+79990001122",
            address="ул. Ленина, 1",
        )
        self.client.force_login(self.other)
        response = self.client.get(order.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_buyer_cannot_open_manager_panel(self):
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("orders:manage"))
        self.assertEqual(response.status_code, 403)

    def test_manager_can_change_order_status(self):
        order = create_order(
            user=self.buyer,
            cart_items={str(self.product.pk): 1},
            full_name="Иван Иванов",
            phone="+79990001122",
            address="ул. Ленина, 1",
        )
        self.client.force_login(self.manager)
        self.client.post(
            reverse("orders:change_status", args=[order.pk]),
            {"status": Order.Status.PAID},
        )
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
