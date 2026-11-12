from django.db import transaction
from django.db.models import F
from django.utils.translation import gettext as _

from .models import CartItem, Order, OrderItem, Product


class StockError(Exception):
    pass


@transaction.atomic
def place_order(user, form):
    """Krijon porosinë nga shporta dhe zbret stokun; e gjithë procedura është atomike."""
    cart_items = list(CartItem.objects.filter(user=user).select_related('product'))
    if not cart_items:
        raise StockError(_('Shporta është bosh.'))

    order = form.save(commit=False)
    order.user = user
    order.save()

    for item in cart_items:
        p = item.product
        # UPDATE me kusht: zbret vetëm nëse ka stok të mjaftueshëm (e sigurt edhe me porosi të njëkohshme)
        updated = Product.objects.filter(
            pk=p.pk, quantity_in_stock__gte=item.quantity
        ).update(quantity_in_stock=F('quantity_in_stock') - item.quantity)
        if not updated:
            p.refresh_from_db()
            raise StockError(
                _('“%(name)s” nuk ka stok të mjaftueshëm (në stok: %(n)s). Rregulloje sasinë në shportë.')
                % {'name': p.name, 'n': p.quantity_in_stock})
        OrderItem.objects.create(order=order, product=p, product_name=p.name,
                                 price=p.price, quantity=item.quantity)

    CartItem.objects.filter(user=user).delete()
    return order


@transaction.atomic
def set_order_status(order, new_status):
    """Ndryshon statusin; anulimi e kthen stokun. Porosia e anuluar nuk rihapet."""
    if new_status == order.status:
        return False
    if order.status == Order.CANCELLED:
        raise ValueError(_('Porosia e anuluar nuk mund të rihapet.'))
    if new_status == Order.CANCELLED:
        for item in order.items.all():
            if item.product_id:
                Product.objects.filter(pk=item.product_id).update(
                    quantity_in_stock=F('quantity_in_stock') + item.quantity)
    order.status = new_status
    order.save(update_fields=['status'])
    return True
