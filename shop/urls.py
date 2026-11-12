from django.urls import path

from . import views

urlpatterns = [
    path('', views.login_view, name='login'),
    path('signup/', views.signup_view, name='signup'),
    path('verify/', views.verify_email, name='verify_email'),
    path('logout/', views.logout_view, name='logout'),
    path('home/', views.home, name='home'),
    path('products/', views.products, name='products'),
    path('product/<int:id>/', views.product_detail, name='product_detail'),
    path('about/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),

    # shporta dhe porositë
    path('cart/', views.cart, name='cart'),
    path('add_to_cart/<int:id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:id>/', views.update_cart, name='update_cart'),
    path('remove-from-cart/<int:id>/', views.remove_from_cart, name='remove_from_cart'),
    path('checkout/', views.checkout, name='checkout'),
    path('orders/', views.my_orders, name='my_orders'),
    path('orders/<int:id>/', views.order_detail, name='order_detail'),
    path('orders/<int:id>/cancel/', views.cancel_order, name='cancel_order'),

    # chatbot
    path('chatbot/', views.chatbot_api, name='chatbot'),

    # paneli i adminit
    path('panel/', views.panel_dashboard, name='panel_dashboard'),
    path('panel/products/', views.panel_products, name='panel_products'),
    path('panel/products/add/', views.panel_product_form, name='panel_product_add'),
    path('panel/products/<int:id>/edit/', views.panel_product_form, name='panel_product_edit'),
    path('panel/products/<int:id>/delete/', views.panel_product_delete, name='panel_product_delete'),
    path('panel/products/<int:id>/stock/', views.panel_stock_update, name='panel_stock_update'),
    path('panel/orders/', views.panel_orders, name='panel_orders'),
    path('panel/orders/<int:id>/', views.panel_order_detail, name='panel_order_detail'),
]
