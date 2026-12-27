from decimal import Decimal
from django.db import transaction
from django.db.models import F
from catalog.models import Product
from .models import Order, OrderItem

class OrderError(Exception):
    """Ошибка бизнес-логики при оформлении или смене статуса заказа."""

@transaction.atomic
def create_order(*, user, cart_items, full_name, phone, address, comment=""):
    """Создаёт заказ, списывает остатки и фиксирует цены на момент покупки."""
    if not cart_items:
        raise OrderError("Корзина пуста.")

    product_ids = [int(pk) for pk in cart_items.keys()]
    products = {
        p.pk: p
        for p in Product.objects.select_for_update().filter(pk__in=product_ids, is_active=True)
    }

    prepared = []
    total = Decimal("0")
    for raw_id, quantity in cart_items.items():
        product = products.get(int(raw_id))
        if product is None:
            raise OrderError("Один из товаров больше недоступен для заказа.")
        if quantity <= 0 or product.stock < quantity:
            raise OrderError(
                f"Недостаточно товара «{product.name}» на складе (доступно: {product.stock} шт.)."
            )
        prepared.append((product, quantity))
        total += product.price * quantity

    order = Order.objects.create(
        user=user,
        full_name=full_name,
        phone=phone,
        address=address,
        comment=comment,
        total=total,
    )

    for product, quantity in prepared:
        OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            price=product.price,
            quantity=quantity,
        )
        Product.objects.filter(pk=product.pk).update(stock=F("stock") - quantity)

    return order
