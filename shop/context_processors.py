from django.db.models import Sum

from .models import CartItem


def cart_count(request):
    if request.user.is_authenticated:
        total = CartItem.objects.filter(user=request.user).aggregate(n=Sum('quantity'))['n']
        return {'cart_count': total or 0}
    return {'cart_count': 0}
