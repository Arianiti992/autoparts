from decimal import Decimal

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext, gettext_lazy


class Category(models.Model):
    name = models.CharField(max_length=60, unique=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name


class CarMake(models.Model):
    """Marka e veturës (p.sh. Volkswagen)."""
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class CarModel(models.Model):
    """Modeli i veturës (p.sh. Golf) i lidhur me një markë."""
    make = models.ForeignKey(CarMake, related_name='models', on_delete=models.CASCADE)
    name = models.CharField(max_length=50)

    class Meta:
        ordering = ['make__name', 'name']
        unique_together = ('make', 'name')

    def __str__(self):
        return f"{self.make.name} {self.name}"


class ProductQuerySet(models.QuerySet):
    def search(self, q=None, category=None, make=None, model=None, year=None):
        """Filtrim i përbashkët për faqen e produkteve dhe për chatbot-in."""
        qs = self
        if q:
            for word in q.split():
                qs = qs.filter(Q(name__icontains=word) | Q(description__icontains=word)
                               | Q(category__name__icontains=word))
        if category:
            qs = qs.filter(category_id=category)
        if make or model or year:
            compat = Compatibility.objects.all()
            if model:
                compat = compat.filter(car_model_id=model)
            elif make:
                compat = compat.filter(car_model__make_id=make)
            if year:
                compat = compat.filter(
                    Q(year_from__isnull=True) | Q(year_from__lte=year),
                    Q(year_to__isnull=True) | Q(year_to__gte=year),
                )
            # pjesët universale shfaqen gjithmonë, pjesa tjetër sipas përputhshmërisë
            qs = qs.filter(Q(is_universal=True) | Q(pk__in=compat.values('product_id')))
        return qs.distinct()


class Product(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField()
    price = models.DecimalField(max_digits=8, decimal_places=2)
    image = models.ImageField(upload_to='products/', blank=True)
    quantity_in_stock = models.PositiveIntegerField(default=0)
    category = models.ForeignKey(Category, null=True, blank=True,
                                 related_name='products', on_delete=models.SET_NULL)
    is_universal = models.BooleanField(
        default=False,
        help_text=gettext_lazy('Pjesë që i përshtatet çdo veture (p.sh. vaj, disa filtra).'))

    objects = ProductQuerySet.as_manager()

    def __str__(self):
        return self.name

    @property
    def in_stock(self):
        return self.quantity_in_stock > 0


class Compatibility(models.Model):
    """Cilat vetura (model + vite prej/deri) i përshtatet një produkti."""
    product = models.ForeignKey(Product, related_name='compatibilities', on_delete=models.CASCADE)
    car_model = models.ForeignKey(CarModel, related_name='compatibilities', on_delete=models.CASCADE)
    year_from = models.PositiveSmallIntegerField(null=True, blank=True)
    year_to = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        verbose_name_plural = 'compatibilities'

    def __str__(self):
        return f"{self.product} -> {self.car_model} ({self.years})"

    @property
    def years(self):
        if self.year_from and self.year_to:
            return f"{self.year_from}–{self.year_to}"
        if self.year_from:
            return f"{self.year_from}+"
        if self.year_to:
            return gettext("deri %(year)s") % {'year': self.year_to}
        return gettext("të gjitha vitet")


class CartItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    @property
    def subtotal(self):
        return self.product.price * self.quantity


class Review(models.Model):
    product = models.ForeignKey(Product, related_name='reviews', on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField(choices=[(i, i) for i in range(1, 6)])
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.product.name}"


class Order(models.Model):
    PENDING = 'pending'
    SHIPPED = 'shipped'
    DELIVERED = 'delivered'
    CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (PENDING, gettext_lazy('Në pritje')),
        (SHIPPED, gettext_lazy('E dërguar')),
        (DELIVERED, gettext_lazy('E pranuar')),
        (CANCELLED, gettext_lazy('E anuluar')),
    ]

    user = models.ForeignKey(User, related_name='orders', on_delete=models.CASCADE)
    full_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=60)
    note = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Porosia #{self.pk} - {self.user.username}"

    @property
    def total(self):
        return sum((i.subtotal for i in self.items.all()), Decimal('0'))


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    # produkti mund të fshihet më vonë; emri dhe çmimi ruhen në porosi
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveIntegerField()

    @property
    def subtotal(self):
        return self.price * self.quantity
