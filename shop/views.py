import json
import logging
import random
import time
from datetime import date

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.utils.translation import gettext as _

from . import chatbot
from .emails import notify_owner, send_verification_code
from .forms import CheckoutForm, CompatibilityFormSet, ProductForm, SignupForm
from .models import (CarMake, CarModel, CartItem, Category, Order, Product,
                     Review)
from .services import StockError, place_order, set_order_status

staff_required = user_passes_test(lambda u: u.is_active and u.is_staff, login_url='login')


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ AUTH
def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    error = None
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        user = authenticate(request, username=username, password=request.POST.get('password', ''))
        if user:
            login(request, user)
            nxt = request.POST.get('next') or request.GET.get('next')
            if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
                return redirect(nxt)
            return redirect('panel_dashboard' if user.is_staff else 'home')
        error = _('Username ose fjalëkalimi është i gabuar.')
    return render(request, 'login.html', {'error': error, 'next': request.GET.get('next', '')})


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = SignupForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        code = f'{random.randint(0, 999999):06d}'
        try:
            send_verification_code(d['email'], code)
        except Exception:  # noqa: BLE001 - SMTP i padisponueshëm / i konfiguruar gabim
            logging.getLogger(__name__).exception('Kodi nuk u dërgua')
            form.add_error('email', _('Nuk u dërgua dot emaili. Provo përsëri pas pak.'))
        else:
            request.session['pending'] = {
                'username': d['username'], 'email': d['email'],
                'password': make_password(d['password']), 'code': code,
                'expires': time.time() + settings.VERIFY_CODE_MINUTES * 60, 'tries': 0,
            }
            return redirect('verify_email')
    return render(request, 'signup.html', {'form': form})


def verify_email(request):
    pending = request.session.get('pending')
    if not pending:
        return redirect('signup')
    error = None
    if request.method == 'POST':
        if request.POST.get('resend'):
            code = f'{random.randint(0, 999999):06d}'
            try:
                send_verification_code(pending['email'], code)
                pending.update(code=code, expires=time.time() + settings.VERIFY_CODE_MINUTES * 60, tries=0)
                request.session['pending'] = pending
                messages.success(request, _('Të dërguam një kod të ri.'))
            except Exception:  # noqa: BLE001
                logging.getLogger(__name__).exception('Kodi nuk u ridërgua')
                error = _('Nuk u dërgua dot emaili. Provo përsëri pas pak.')
        elif time.time() > pending['expires']:
            error = _('Kodi ka skaduar. Kërko një kod të ri.')
        elif pending['tries'] >= 5:
            error = _('Shumë përpjekje të gabuara. Kërko një kod të ri.')
        elif request.POST.get('code', '').strip() == pending['code']:
            if User.objects.filter(username__iexact=pending['username']).exists() \
                    or User.objects.filter(email__iexact=pending['email']).exists():
                del request.session['pending']
                messages.error(request, _('Ky username ose email u përdor ndërkohë. Provo përsëri.'))
                return redirect('signup')
            User.objects.create(username=pending['username'], email=pending['email'],
                                password=pending['password'])  # hash-i, jo fjalëkalimi i hapur
            del request.session['pending']
            messages.success(request, _('Llogaria u krijua. Tani mund të kyçesh.'))
            return redirect('login')
        else:
            pending['tries'] += 1
            request.session['pending'] = pending
            error = _('Kodi është i gabuar.')
    return render(request, 'verify_email.html', {'error': error, 'email': pending['email'],
                                                 'minutes': settings.VERIFY_CODE_MINUTES,
                                                 'email_real': settings.EMAIL_IS_REAL})


def logout_view(request):
    logout(request)
    return redirect('login')


# ------------------------------------------------------------------ KATALOGU
@login_required
def home(request):
    return render(request, 'home.html', {
        'categories': Category.objects.annotate(n=Count('products')),
        'products': Product.objects.select_related('category').order_by('-id')[:8],
        **_vehicle_filter_context(),
    })


def _vehicle_filter_context():
    return {
        'makes': CarMake.objects.all(),
        'car_models': CarModel.objects.select_related('make'),
        'years': range(date.today().year + 1, 1979, -1),
    }


@login_required
def products(request):
    q = request.GET.get('q', '').strip()
    category = _int(request.GET.get('category'))
    make = _int(request.GET.get('make'))
    model = _int(request.GET.get('model'))
    year = _int(request.GET.get('year'))

    qs = Product.objects.select_related('category').search(
        q=q, category=category, make=make, model=model, year=year).order_by('name')
    page = Paginator(qs, 12).get_page(request.GET.get('page'))

    params = request.GET.copy()
    params.pop('page', None)
    vehicle = None
    if model:
        vehicle = CarModel.objects.select_related('make').filter(pk=model).first()
    elif make:
        vehicle = CarMake.objects.filter(pk=make).first()

    return render(request, 'products.html', {
        'page': page, 'q': q, 'sel_category': category, 'sel_make': make,
        'sel_model': model, 'sel_year': year, 'vehicle': vehicle,
        'querystring': params.urlencode(),
        'categories': Category.objects.all(),
        **_vehicle_filter_context(),
    })


@login_required
def product_detail(request, id):
    product = get_object_or_404(Product.objects.select_related('category'), id=id)

    if request.method == 'POST':
        rating = _int(request.POST.get('rating'))
        comment = request.POST.get('comment', '').strip()
        if rating is None or not 1 <= rating <= 5 or not comment:
            messages.error(request, _('Vlerësimi duhet të jetë nga 1 në 5 dhe komenti nuk mund të jetë bosh.'))
        else:
            Review.objects.create(product=product, user=request.user, rating=rating, comment=comment)
            notify_owner(
                f'Review i ri: {product.name} ({rating}/5)',
                f'Produkti: {product.name}\nNga: {request.user.username} {request.user.email}\n'
                f'Vlerësimi: {rating}/5\n\n{comment}', reply_to=request.user.email or None)
            messages.success(request, _('Faleminderit për vlerësimin!'))
        return redirect('product_detail', id=product.id)

    return render(request, 'product_detail.html', {
        'product': product,
        'reviews': product.reviews.select_related('user').order_by('-created_at'),
        'compatibilities': product.compatibilities.select_related('car_model__make'),
    })


@login_required
def about(request):
    return render(request, 'about.html')


@login_required
def contact(request):
    if request.method == 'POST':
        message = request.POST.get('message', '').strip()
        if message:
            email = request.POST.get('email', '').strip()
            notify_owner(f"Mesazh i ri nga {request.POST.get('name', '').strip() or request.user.username}",
                         f"Nga: {request.POST.get('name', '').strip()} <{email}> (përdoruesi: {request.user.username})\n\n{message}",
                         reply_to=email or None)
        messages.success(request, _('Mesazhi u dërgua. Do t’ju përgjigjemi sa më shpejt.'))
        return redirect('contact')
    return render(request, 'contact_us.html')


# ------------------------------------------------------------------ SHPORTA
@login_required
def cart(request):
    items = CartItem.objects.filter(user=request.user).select_related('product')
    total = sum(i.subtotal for i in items)
    return render(request, 'cart.html', {'items': items, 'total': total})


@login_required
@require_POST
def add_to_cart(request, id):
    product = get_object_or_404(Product, id=id)
    item = CartItem.objects.filter(user=request.user, product=product).first()
    current = item.quantity if item else 0
    if current + 1 > product.quantity_in_stock:
        messages.error(request, _('“%(name)s” nuk ka më stok të mjaftueshëm.') % {'name': product.name})
    else:
        if item:
            item.quantity += 1
            item.save()
        else:
            CartItem.objects.create(user=request.user, product=product)
        messages.success(request, _('“%(name)s” u shtua në shportë.') % {'name': product.name})
    nxt = request.POST.get('next')
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return redirect(nxt)
    return redirect('products')


@login_required
@require_POST
def update_cart(request, id):
    item = get_object_or_404(CartItem, id=id, user=request.user)
    qty = _int(request.POST.get('quantity'))
    if qty is None or qty < 0:
        messages.error(request, _('Sasia nuk është e vlefshme.'))
    elif qty == 0:
        item.delete()
    elif qty > item.product.quantity_in_stock:
        messages.error(request, _('Në stok janë vetëm %(n)s copë të “%(name)s”.') % {'n': item.product.quantity_in_stock, 'name': item.product.name})
    else:
        item.quantity = qty
        item.save()
    return redirect('cart')


@login_required
@require_POST
def remove_from_cart(request, id):
    get_object_or_404(CartItem, id=id, user=request.user).delete()
    return redirect('cart')


# ------------------------------------------------------------------ POROSITË
@login_required
def checkout(request):
    items = CartItem.objects.filter(user=request.user).select_related('product')
    if not items:
        messages.error(request, _('Shporta është bosh.'))
        return redirect('cart')
    total = sum(i.subtotal for i in items)
    form = CheckoutForm(request.POST or None, initial={'full_name': request.user.get_full_name()})
    if request.method == 'POST' and form.is_valid():
        try:
            order = place_order(request.user, form)
        except StockError as e:
            messages.error(request, str(e))
            return redirect('cart')
        messages.success(request, _('Porosia #%(id)s u dërgua me sukses!') % {'id': order.pk})
        return redirect('order_detail', id=order.pk)
    return render(request, 'checkout.html', {'form': form, 'items': items, 'total': total})


@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user).prefetch_related('items')
    return render(request, 'orders.html', {'orders': orders})


@login_required
def order_detail(request, id):
    order = get_object_or_404(Order.objects.prefetch_related('items'), id=id, user=request.user)
    return render(request, 'order_detail.html', {'order': order})


@login_required
@require_POST
def cancel_order(request, id):
    order = get_object_or_404(Order, id=id, user=request.user)
    if order.status != Order.PENDING:
        messages.error(request, _('Mund të anulohen vetëm porositë në pritje.'))
    else:
        set_order_status(order, Order.CANCELLED)
        messages.success(request, _('Porosia #%(id)s u anulua.') % {'id': order.pk})
    return redirect('order_detail', id=order.pk)


# ------------------------------------------------------------------ CHATBOT
@login_required
@require_POST
def chatbot_api(request):
    try:
        payload = json.loads(request.body or b'{}')
    except ValueError:
        return JsonResponse({'error': _('Kërkesë e pavlefshme.')}, status=400)
    message = str(payload.get('message', '')).strip()[:500]
    if not message:
        return JsonResponse({'error': _('Shkruaj një mesazh.')}, status=400)
    history = payload.get('history')
    return JsonResponse(chatbot.answer(message, history if isinstance(history, list) else []))


# ------------------------------------------------------------------ PANELI I ADMINIT
LOW_STOCK = 5


@staff_required
def panel_dashboard(request):
    by_status = {s: Order.objects.filter(status=s).count() for s, _ in Order.STATUS_CHOICES}
    return render(request, 'panel/dashboard.html', {
        'section': 'dashboard',
        'product_count': Product.objects.count(),
        'order_count': Order.objects.count(),
        'by_status': [(label, by_status[s], s) for s, label in Order.STATUS_CHOICES],
        'low_stock': Product.objects.filter(quantity_in_stock__lte=LOW_STOCK).order_by('quantity_in_stock')[:10],
        'low_limit': LOW_STOCK,
        'recent_orders': Order.objects.select_related('user').prefetch_related('items')[:5],
    })


@staff_required
def panel_products(request):
    q = request.GET.get('q', '').strip()
    qs = Product.objects.select_related('category').order_by('name')
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(category__name__icontains=q))
    if request.GET.get('low'):
        qs = qs.filter(quantity_in_stock__lte=LOW_STOCK)
    return render(request, 'panel/products.html', {
        'section': 'products',
        'products': qs, 'q': q, 'low': request.GET.get('low'), 'low_limit': LOW_STOCK})


@staff_required
@require_POST
def panel_stock_update(request, id):
    product = get_object_or_404(Product, id=id)
    qty = _int(request.POST.get('quantity'))
    if qty is None or qty < 0:
        messages.error(request, _('Stoku duhet të jetë numër jonegativ.'))
    else:
        product.quantity_in_stock = qty
        product.save(update_fields=['quantity_in_stock'])
        messages.success(request, _('Stoku i “%(name)s” u ndryshua në %(n)s.') % {'name': product.name, 'n': qty})
    return redirect('panel_products')


@staff_required
def panel_product_form(request, id=None):
    product = get_object_or_404(Product, id=id) if id else None
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    formset = CompatibilityFormSet(request.POST or None, instance=product)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            saved = form.save()
            formset = CompatibilityFormSet(request.POST, instance=saved)
            if formset.is_valid():
                formset.save()
                messages.success(request, _('Produkti “%(name)s” u ruajt.') % {'name': saved.name})
                return redirect('panel_products')
            transaction.set_rollback(True)
    return render(request, 'panel/product_form.html', {
        'section': 'products',
        'form': form, 'formset': formset, 'product': product})


@staff_required
@require_POST
def panel_product_delete(request, id):
    product = get_object_or_404(Product, id=id)
    name = product.name
    product.delete()
    messages.success(request, _('Produkti “%(name)s” u fshi.') % {'name': name})
    return redirect('panel_products')


@staff_required
def panel_orders(request):
    status = request.GET.get('status', '')
    qs = Order.objects.select_related('user').prefetch_related('items')
    if status in dict(Order.STATUS_CHOICES):
        qs = qs.filter(status=status)
    return render(request, 'panel/orders.html', {
        'section': 'orders',
        'orders': qs, 'status': status, 'statuses': Order.STATUS_CHOICES})


@staff_required
def panel_order_detail(request, id):
    order = get_object_or_404(Order.objects.select_related('user').prefetch_related('items'), id=id)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status not in dict(Order.STATUS_CHOICES):
            messages.error(request, _('Status i pavlefshëm.'))
        else:
            try:
                if set_order_status(order, new_status):
                    messages.success(request, _('Statusi u ndryshua në “%(status)s”.') % {'status': order.get_status_display()})
            except ValueError as e:
                messages.error(request, str(e))
        return redirect('panel_order_detail', id=order.pk)
    return render(request, 'panel/order_detail.html', {
        'section': 'orders',
        'order': order, 'statuses': Order.STATUS_CHOICES})
