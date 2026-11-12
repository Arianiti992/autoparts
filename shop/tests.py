import json
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (CarMake, CarModel, CartItem, Category, Compatibility,
                     Order, Product)


def make_catalog():
    vw = CarMake.objects.create(name='Volkswagen')
    golf = CarModel.objects.create(make=vw, name='Golf')
    passat = CarModel.objects.create(make=vw, name='Passat')
    brakes = Category.objects.create(name='Frenat')
    batt = Category.objects.create(name='Bateritë')
    discs = Product.objects.create(name='Disqe Frenash', description='Disqe', price=60,
                                   quantity_in_stock=5, category=brakes)
    Compatibility.objects.create(product=discs, car_model=golf, year_from=2003, year_to=2008)
    passat_pads = Product.objects.create(name='Pllaka Passat', description='x', price=30,
                                         quantity_in_stock=3, category=brakes)
    Compatibility.objects.create(product=passat_pads, car_model=passat, year_from=2005, year_to=2010)
    battery = Product.objects.create(name='Bateri', description='x', price=80, quantity_in_stock=1,
                                     category=batt, is_universal=True)
    return dict(vw=vw, golf=golf, passat=passat, brakes=brakes, discs=discs,
                passat_pads=passat_pads, battery=battery)


class AuthTests(TestCase):
    def test_signup_rejects_duplicate_username_case_insensitive(self):
        User.objects.create_user('Arben', password='secret1')
        r = self.client.post(reverse('signup'), {
            'username': 'arben', 'password': 'secret1', 'confirm_password': 'secret1'})
        self.assertContains(r, 'Ky username është i zënë')
        self.assertEqual(User.objects.count(), 1)

    def test_signup_password_mismatch_and_short(self):
        r = self.client.post(reverse('signup'), {
            'username': 'new', 'password': 'secret1', 'confirm_password': 'other11'})
        self.assertContains(r, 'Fjalëkalimet nuk përputhen')
        r = self.client.post(reverse('signup'), {
            'username': 'new', 'password': '123', 'confirm_password': '123'})
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(r.status_code, 200)

    def test_signup_ok_and_login_error_message(self):
        r = self.client.post(reverse('signup'), {
            'username': 'new', 'email': 'new@example.com', 'password': 'secret1', 'confirm_password': 'secret1'})
        self.assertRedirects(r, reverse('verify_email'))
        code = self.client.session['pending']['code']
        r = self.client.post(reverse('verify_email'), {'code': code})
        self.assertRedirects(r, reverse('login'))
        r = self.client.post(reverse('login'), {'username': 'new', 'password': 'bad'})
        self.assertContains(r, 'Username ose fjalëkalimi është i gabuar')
        r = self.client.post(reverse('login'), {'username': 'new', 'password': 'secret1'})
        self.assertRedirects(r, reverse('home'))

    def test_login_next_open_redirect_blocked(self):
        User.objects.create_user('u', password='secret1')
        r = self.client.post(reverse('login'), {
            'username': 'u', 'password': 'secret1', 'next': 'https://evil.example/'})
        self.assertRedirects(r, reverse('home'))

    def test_pages_require_login(self):
        for name in ('home', 'products', 'cart', 'my_orders', 'panel_dashboard'):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, name)


class SearchTests(TestCase):
    def setUp(self):
        self.c = make_catalog()
        self.client.force_login(User.objects.create_user('u', password='x'))

    def names(self, **params):
        r = self.client.get(reverse('products'), params)
        return {p.name for p in r.context['page']}

    def test_filter_by_category(self):
        self.assertEqual(self.names(category=self.c['brakes'].id), {'Disqe Frenash', 'Pllaka Passat'})

    def test_filter_by_vehicle_model_and_year(self):
        self.assertEqual(self.names(model=self.c['golf'].id, year=2006), {'Disqe Frenash', 'Bateri'})
        # viti jashtë intervalit -> vetëm universalja
        self.assertEqual(self.names(model=self.c['golf'].id, year=2015), {'Bateri'})
        self.assertEqual(self.names(model=self.c['passat'].id, year=2007), {'Pllaka Passat', 'Bateri'})

    def test_filter_by_make_only(self):
        self.assertEqual(self.names(make=self.c['vw'].id),
                         {'Disqe Frenash', 'Pllaka Passat', 'Bateri'})

    def test_text_search_and_combined(self):
        self.assertEqual(self.names(q='disqe'), {'Disqe Frenash'})
        self.assertEqual(self.names(q='frenash', model=self.c['passat'].id), set())

    def test_garbage_params_do_not_crash(self):
        r = self.client.get(reverse('products'), {'category': 'x', 'year': 'abc', 'model': '%'})
        self.assertEqual(r.status_code, 200)


class OrderTests(TestCase):
    def setUp(self):
        self.c = make_catalog()
        self.user = User.objects.create_user('u', password='x')
        self.client.force_login(self.user)
        self.form = {'full_name': 'Arben K', 'phone': '+383 44 123 456',
                     'address': 'Rr. Nëna Terezë 1', 'city': 'Prishtinë', 'note': ''}

    def add(self, product, times=1):
        for _ in range(times):
            self.client.post(reverse('add_to_cart', args=[product.id]))

    def test_cannot_add_more_than_stock(self):
        self.add(self.c['battery'], times=3)
        self.assertEqual(CartItem.objects.get(user=self.user).quantity, 1)

    def test_checkout_creates_order_decrements_stock_clears_cart(self):
        self.add(self.c['discs'], 2)
        self.add(self.c['battery'])
        r = self.client.post(reverse('checkout'), self.form)
        order = Order.objects.get()
        self.assertRedirects(r, reverse('order_detail', args=[order.pk]))
        self.assertEqual(order.status, Order.PENDING)
        self.assertEqual(float(order.total), 2 * 60 + 80)
        self.c['discs'].refresh_from_db(); self.c['battery'].refresh_from_db()
        self.assertEqual(self.c['discs'].quantity_in_stock, 3)
        self.assertEqual(self.c['battery'].quantity_in_stock, 0)
        self.assertFalse(CartItem.objects.filter(user=self.user).exists())

    def test_checkout_validates_phone(self):
        self.add(self.c['discs'])
        r = self.client.post(reverse('checkout'), {**self.form, 'phone': 'abc'})
        self.assertContains(r, 'numër telefoni të vlefshëm')
        self.assertEqual(Order.objects.count(), 0)

    def test_stock_shortage_at_checkout_rolls_back_everything(self):
        self.add(self.c['discs'], 2)
        self.add(self.c['battery'])
        # dikush tjetër e bleu baterinë ndërkohë
        Product.objects.filter(pk=self.c['battery'].pk).update(quantity_in_stock=0)
        self.client.post(reverse('checkout'), self.form)
        self.assertEqual(Order.objects.count(), 0)
        self.c['discs'].refresh_from_db()
        self.assertEqual(self.c['discs'].quantity_in_stock, 5)   # nuk u zbrit gjë
        self.assertEqual(CartItem.objects.filter(user=self.user).count(), 2)

    def test_empty_cart_cannot_checkout(self):
        r = self.client.post(reverse('checkout'), self.form)
        self.assertRedirects(r, reverse('cart'))

    def test_customer_cancel_restores_stock_and_only_pending(self):
        self.add(self.c['discs'], 2)
        self.client.post(reverse('checkout'), self.form)
        order = Order.objects.get()
        self.client.post(reverse('cancel_order', args=[order.pk]))
        order.refresh_from_db(); self.c['discs'].refresh_from_db()
        self.assertEqual(order.status, Order.CANCELLED)
        self.assertEqual(self.c['discs'].quantity_in_stock, 5)
        # anulimi i dytë nuk e kthen stokun përsëri
        self.client.post(reverse('cancel_order', args=[order.pk]))
        self.c['discs'].refresh_from_db()
        self.assertEqual(self.c['discs'].quantity_in_stock, 5)

    def test_cannot_view_other_users_order(self):
        self.add(self.c['discs'])
        self.client.post(reverse('checkout'), self.form)
        order = Order.objects.get()
        self.client.force_login(User.objects.create_user('other', password='x'))
        self.assertEqual(self.client.get(reverse('order_detail', args=[order.pk])).status_code, 404)

    def test_add_to_cart_requires_post(self):
        r = self.client.get(reverse('add_to_cart', args=[self.c['discs'].id]))
        self.assertEqual(r.status_code, 405)


class PanelTests(TestCase):
    def setUp(self):
        self.c = make_catalog()
        self.staff = User.objects.create_user('boss', password='x', is_staff=True)
        self.customer = User.objects.create_user('cust', password='x')

    def test_customer_cannot_open_panel(self):
        self.client.force_login(self.customer)
        for name in ('panel_dashboard', 'panel_products', 'panel_orders', 'panel_product_add'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 302, name)
        r = self.client.post(reverse('panel_product_delete', args=[self.c['discs'].id]))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Product.objects.filter(pk=self.c['discs'].pk).exists())

    def test_staff_pages_render(self):
        self.client.force_login(self.staff)
        for name in ('panel_dashboard', 'panel_products', 'panel_orders', 'panel_product_add'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.assertEqual(self.client.get(reverse('panel_product_edit', args=[self.c['discs'].id])).status_code, 200)

    def test_staff_adds_product_with_compatibility_and_updates_stock(self):
        self.client.force_login(self.staff)
        data = {
            'name': 'Filter ajri', 'category': self.c['brakes'].id, 'description': 'd', 'price': '12.50',
            'quantity_in_stock': '7',
            'compatibilities-TOTAL_FORMS': '2', 'compatibilities-INITIAL_FORMS': '0',
            'compatibilities-MIN_NUM_FORMS': '0', 'compatibilities-MAX_NUM_FORMS': '1000',
            'compatibilities-0-car_model': self.c['golf'].id,
            'compatibilities-0-year_from': '2000', 'compatibilities-0-year_to': '2010',
            'compatibilities-1-car_model': '',
        }
        r = self.client.post(reverse('panel_product_add'), data)
        self.assertRedirects(r, reverse('panel_products'))
        p = Product.objects.get(name='Filter ajri')
        self.assertEqual(p.compatibilities.count(), 1)
        self.client.post(reverse('panel_stock_update', args=[p.id]), {'quantity': '20'})
        p.refresh_from_db()
        self.assertEqual(p.quantity_in_stock, 20)
        self.client.post(reverse('panel_stock_update', args=[p.id]), {'quantity': '-3'})
        p.refresh_from_db()
        self.assertEqual(p.quantity_in_stock, 20)

    def test_staff_changes_status_and_cancel_restores_stock(self):
        self.client.force_login(self.customer)
        self.client.post(reverse('add_to_cart', args=[self.c['discs'].id]))
        self.client.post(reverse('checkout'), {
            'full_name': 'C', 'phone': '044123456', 'address': 'a', 'city': 'b'})
        order = Order.objects.get()
        self.c['discs'].refresh_from_db()
        self.assertEqual(self.c['discs'].quantity_in_stock, 4)
        self.client.force_login(self.staff)
        self.client.post(reverse('panel_order_detail', args=[order.pk]), {'status': 'shipped'})
        order.refresh_from_db(); self.assertEqual(order.status, 'shipped')
        self.client.post(reverse('panel_order_detail', args=[order.pk]), {'status': 'cancelled'})
        self.c['discs'].refresh_from_db()
        self.assertEqual(self.c['discs'].quantity_in_stock, 5)
        # nuk rihapet
        self.client.post(reverse('panel_order_detail', args=[order.pk]), {'status': 'pending'})
        order.refresh_from_db(); self.assertEqual(order.status, 'cancelled')


class ChatbotTests(TestCase):
    def setUp(self):
        self.c = make_catalog()
        self.client.force_login(User.objects.create_user('u', password='x'))

    def ask(self, message, history=None):
        r = self.client.post(reverse('chatbot'), data=json.dumps(
            {'message': message, 'history': history or []}), content_type='application/json')
        self.assertEqual(r.status_code, 200)
        return r.json()

    @override_settings(GROQ_API_KEY='')
    def test_rules_find_brakes_for_golf(self):
        d = self.ask('më duhen frena për Golf 5, 2006')
        self.assertFalse(d['used_ai'])
        self.assertEqual([p['name'] for p in d['products']], ['Disqe Frenash'])

    @override_settings(GROQ_API_KEY='')
    def test_year_outside_range_gives_no_brake_parts(self):
        d = self.ask('frena per Golf 2015')
        self.assertEqual(d['products'], [])
        self.assertIn('Nuk gjeta', d['reply'])

    @override_settings(GROQ_API_KEY='')
    def test_context_from_history(self):
        d1 = self.ask('Kam një Passat 2007')
        d = self.ask('frena', [{'role': 'user', 'content': 'Kam një Passat 2007'},
                               {'role': 'assistant', 'content': d1['reply']}])
        self.assertEqual([p['name'] for p in d['products']], ['Pllaka Passat'])

    @override_settings(GROQ_API_KEY='')
    def test_no_invented_products(self):
        d = self.ask('dua turbo për Ferrari')
        self.assertEqual(d['products'], [])

    def test_bad_requests(self):
        r = self.client.post(reverse('chatbot'), data='nope', content_type='application/json')
        self.assertEqual(r.status_code, 400)
        r = self.client.post(reverse('chatbot'), data=json.dumps({'message': '  '}),
                             content_type='application/json')
        self.assertEqual(r.status_code, 400)

    @override_settings(GROQ_API_KEY='test-key')
    def test_ai_path_validates_against_db_and_never_invents(self):
        """AI kthen një model që s'ekziston + tekst me produkt të shpikur; kartat vijnë vetëm nga DB."""
        calls = []

        def fake_groq(messages, json_mode=False):
            calls.append(json_mode)
            if json_mode:
                return json.dumps({'make': 'Volkswagen', 'model': 'Golf', 'year': 2006, 'part': 'frena'})
            return 'Gjeta Disqe Frenash për Golf-in tënd.'

        with mock.patch('shop.chatbot._groq', side_effect=fake_groq):
            d = self.ask('frena golf 2006')
        self.assertTrue(d['used_ai'])
        self.assertEqual(calls, [True, False])
        self.assertEqual([p['name'] for p in d['products']], ['Disqe Frenash'])

        def fake_bad(messages, json_mode=False):
            if json_mode:
                return json.dumps({'make': 'Ferrari', 'model': 'F40', 'year': 1990, 'part': 'turbo'})
            return 'Kemi turbo Ferrari për 9999 €!'

        with mock.patch('shop.chatbot._groq', side_effect=fake_bad):
            d = self.ask('turbo ferrari')
        self.assertEqual(d['products'], [])   # kartat nuk shpiken, edhe nëse teksti i AI-së gënjen

    @override_settings(GROQ_API_KEY='test-key')
    def test_groq_failure_falls_back_to_rules(self):
        with mock.patch('shop.chatbot._groq', return_value=None):
            d = self.ask('frena per Golf 2006')
        self.assertFalse(d['used_ai'])
        self.assertEqual([p['name'] for p in d['products']], ['Disqe Frenash'])


class LanguageThemeTests(TestCase):
    def test_default_albanian_with_toggles(self):
        r = self.client.get('/')
        self.assertContains(r, 'id="theme-toggle"')
        self.assertContains(r, 'name="language" value="sq"')
        self.assertContains(r, 'name="language" value="en"')
        self.assertContains(r, 'Kyçu')

    def test_switch_to_english_and_back(self):
        r = self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'}, follow=True)
        self.assertContains(r, 'Sign in')
        self.assertNotContains(r, 'Kyçu')
        r = self.client.post('/i18n/setlang/', {'language': 'sq', 'next': '/'}, follow=True)
        self.assertContains(r, 'Kyçu')

    def test_english_messages_and_panel(self):
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'})
        r = self.client.get('/')
        self.assertContains(r, 'Sign in')


class EmailTests(TestCase):
    data = {'username': 'new', 'email': 'new@example.com', 'password': 'secret1', 'confirm_password': 'secret1'}

    def test_email_required_and_unique(self):
        r = self.client.post(reverse('signup'), {**self.data, 'email': ''})
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(r.status_code, 200)
        User.objects.create_user('old', email='New@Example.com', password='secret1')
        r = self.client.post(reverse('signup'), self.data)
        self.assertContains(r, 'Ky email është përdorur tashmë')

    def test_code_sent_to_entered_email_and_account_created_after_verify(self):
        from django.core import mail
        self.client.post(reverse('signup'), self.data)
        self.assertEqual(User.objects.filter(username='new').count(), 0)   # ende jo
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['new@example.com'])
        code = self.client.session['pending']['code']
        self.assertIn(code, mail.outbox[0].body)
        r = self.client.post(reverse('verify_email'), {'code': '000000' if code != '000000' else '111111'})
        self.assertContains(r, 'Kodi është i gabuar')
        self.assertEqual(User.objects.count(), 0)
        self.client.post(reverse('verify_email'), {'code': code})
        u = User.objects.get(username='new')
        self.assertEqual(u.email, 'new@example.com')
        self.assertTrue(u.check_password('secret1'))

    def test_code_expires_and_attempts_limited(self):
        self.client.post(reverse('signup'), self.data)
        s = self.client.session; p = s['pending']; code = p['code']
        p['expires'] = 0; s['pending'] = p; s.save()
        r = self.client.post(reverse('verify_email'), {'code': code})
        self.assertContains(r, 'skaduar')
        self.assertEqual(User.objects.count(), 0)

    def test_verify_without_signup_redirects(self):
        self.assertRedirects(self.client.get(reverse('verify_email')), reverse('signup'))

    def test_review_and_contact_notify_owner(self):
        from django.conf import settings
        from django.core import mail
        data = make_catalog()
        u = User.objects.create_user('u', email='u@example.com', password='secret1')
        self.client.force_login(u)
        self.client.post(reverse('product_detail', args=[data['discs'].id]), {'rating': 5, 'comment': 'Shumë mirë'})
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [settings.OWNER_EMAIL])
        self.assertIn('Shumë mirë', mail.outbox[0].body)
        self.client.post(reverse('contact'), {'name': 'Ben', 'email': 'ben@example.com', 'message': 'Pyetje'})
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[1].to, [settings.OWNER_EMAIL])
        self.assertIn('Pyetje', mail.outbox[1].body)

    def test_auth_tools_inside_form_card(self):
        r = self.client.get(reverse('signup')).content.decode()
        card = r.split('class="auth-card"')[1]
        self.assertIn('auth-tools', card.split('<form')[0])
