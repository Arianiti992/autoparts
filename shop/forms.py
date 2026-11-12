import re

from django import forms
from django.contrib.auth.models import User
from django.forms import inlineformset_factory
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from .models import Compatibility, Order, Product


class SignupForm(forms.Form):
    username = forms.CharField(max_length=150, min_length=3)
    email = forms.EmailField(label=gettext_lazy('Email'), required=True)
    password = forms.CharField(min_length=6, widget=forms.PasswordInput)
    confirm_password = forms.CharField(widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if not re.fullmatch(r'[\w.@+-]+', username):
            raise forms.ValidationError(
                _('Username mund të përmbajë vetëm shkronja, numra dhe . @ + - _'))
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(_('Ky username është i zënë. Zgjidh një tjetër.'))
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(_('Ky email është përdorur tashmë.'))
        return email

    def clean(self):
        data = super().clean()
        if data.get('password') and data.get('confirm_password') \
                and data['password'] != data['confirm_password']:
            self.add_error('confirm_password', _('Fjalëkalimet nuk përputhen.'))
        return data


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ['full_name', 'phone', 'address', 'city', 'note']
        labels = {
            'full_name': gettext_lazy('Emri i plotë'),
            'phone': gettext_lazy('Telefoni'),
            'address': gettext_lazy('Adresa'),
            'city': gettext_lazy('Qyteti'),
            'note': gettext_lazy('Shënim (opsional)'),
        }
        widgets = {'note': forms.Textarea(attrs={'rows': 3})}

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        digits = re.sub(r'\D', '', phone)
        if not re.fullmatch(r'\+?[\d\s\-/()]+', phone) or not 8 <= len(digits) <= 15:
            raise forms.ValidationError(_('Shkruaj një numër telefoni të vlefshëm (p.sh. +383 44 123 456).'))
        return phone


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'category', 'description', 'price',
                  'quantity_in_stock', 'is_universal', 'image']
        widgets = {'description': forms.Textarea(attrs={'rows': 4})}


CompatibilityFormSet = inlineformset_factory(
    Product, Compatibility,
    fields=['car_model', 'year_from', 'year_to'],
    extra=2, can_delete=True,
)
