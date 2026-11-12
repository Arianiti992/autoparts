from django.contrib import admin

from .models import (CarMake, CarModel, CartItem, Category, Compatibility,
                     Order, OrderItem, Product, Review)


class CompatibilityInline(admin.TabularInline):
    model = Compatibility
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price', 'quantity_in_stock', 'is_universal')
    list_filter = ('category', 'is_universal')
    search_fields = ('name',)
    inlines = [CompatibilityInline]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    search_fields = ('name',)


class CarModelInline(admin.TabularInline):
    model = CarModel
    extra = 1


@admin.register(CarMake)
class CarMakeAdmin(admin.ModelAdmin):
    inlines = [CarModelInline]


@admin.register(CarModel)
class CarModelAdmin(admin.ModelAdmin):
    list_display = ('name', 'make')
    list_filter = ('make',)
    search_fields = ('name', 'make__name')


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'quantity')
    list_filter = ('user',)
    search_fields = ('product__name', 'user__username')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'user', 'rating')
    list_filter = ('rating', 'product')
    search_fields = ('product__name', 'user__username')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'product_name', 'price', 'quantity')
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'full_name', 'phone', 'status', 'created_at')
    list_filter = ('status',)
    # statusi ndryshohet vetëm nga paneli (/panel/orders/), ku stoku kthehet automatikisht te anulimi
    readonly_fields = ('status',)
    inlines = [OrderItemInline]
