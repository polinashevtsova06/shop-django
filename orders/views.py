from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from cart.cart import Cart
from .forms import OrderCreateForm, OrderStatusForm
from .models import Order
from .services import OrderError, create_order

@login_required
def order_create(request):
    cart = Cart(request)
    lines = cart.lines()
    if not lines:
        messages.warning(request, "Добавьте хотя бы один товар в корзину.")
        return redirect("cart:detail")
    if request.method == "POST":
        form = OrderCreateForm(request.POST)
        if form.is_valid():
            try:
                order = create_order(
                    user=request.user,
                    cart_items=cart.items,
                    **form.cleaned_data,
                )
            except OrderError as exc:
                messages.error(request, str(exc))
                return redirect("cart:detail")
            cart.clear()
            messages.success(request, f"Заказ №{order.pk} оформлен.")
            return redirect(order)
    else:
        initial_name = f"{request.user.first_name} {request.user.last_name}".strip()
        form = OrderCreateForm(initial={"full_name": initial_name or request.user.username})
    context = {
        "form": form,
        "lines": lines,
        "total": cart.total_price(),
    }
    return render(request, "orders/order_create.html", context)

@login_required
def order_list(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    return render(request, "orders/order_list.html", {"orders": orders})

@login_required
def order_detail(request, pk):
    qs = Order.objects.prefetch_related("items")
    if not request.user.has_perm("orders.change_order"):
        qs = qs.filter(user=request.user)
    order = get_object_or_404(qs, pk=pk)
    status_form = (
        OrderStatusForm(instance=order)
        if request.user.has_perm("orders.change_order")
        else None
    )
    return render(
        request,
        "orders/order_detail.html",
        {"order": order, "status_form": status_form},
    )

@permission_required("orders.change_order", raise_exception=True)
def manager_orders(request):
    status = request.GET.get("status", "")
    orders = Order.objects.select_related("user").prefetch_related("items")
    if status:
        orders = orders.filter(status=status)
    return render(
        request,
        "orders/manager_orders.html",
        {"orders": orders, "statuses": Order.Status.choices, "status": status},
    )

@require_POST
@permission_required("orders.change_order", raise_exception=True)
def order_change_status(request, pk):
    order = get_object_or_404(Order, pk=pk)
    form = OrderStatusForm(request.POST, instance=order)
    if form.is_valid():
        new_status = form.cleaned_data["status"]
        if order.can_transition_to(new_status):
            order.status = new_status
            order.save(update_fields=["status", "updated_at"])
            messages.success(request, f"Статус заказа №{order.pk} обновлён.")
        else:
            messages.error(request, "Недопустимый переход статуса.")
    return redirect(order)
