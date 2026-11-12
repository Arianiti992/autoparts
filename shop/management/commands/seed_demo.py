from django.core.management.base import BaseCommand

from shop.models import CarMake, CarModel, Category, Compatibility, Product

CARS = {
    'Volkswagen': ['Golf', 'Passat', 'Polo'],
    'Audi': ['A3', 'A4'],
    'BMW': ['3 Series', '5 Series'],
    'Mercedes-Benz': ['C-Class', 'E-Class'],
    'Opel': ['Astra', 'Corsa'],
    'Ford': ['Focus', 'Fiesta'],
    'Renault': ['Clio'],
    'Toyota': ['Corolla'],
}

# emri -> (kategoria, universal, [(marka, modeli, prej, deri)], të dhëna për krijim nëse mungon)
PRODUCTS = {
    'Bateri per Veture': ('Bateritë', True, [], None),
    'Motor per Veture': ('Motori', False, [
        ('Volkswagen', 'Golf', 2003, 2008), ('Volkswagen', 'Passat', 2005, 2010)], None),
    'Rrip per Motor': ('Motori', False, [
        ('Volkswagen', 'Golf', 2000, 2010), ('Volkswagen', 'Polo', 2002, 2009),
        ('Opel', 'Astra', 2004, 2012)], None),
    'Filteri i vajit': ('Filtrat', True, [], None),
    'Zingjir per Motor': ('Motori', False, [
        ('Audi', 'A4', 2001, 2008), ('Volkswagen', 'Golf', 2003, 2008)], None),
    'Disqe Frenash': ('Frenat', False, [
        ('Volkswagen', 'Golf', 2003, 2008), ('Volkswagen', 'Passat', 2005, 2010),
        ('Volkswagen', 'Polo', 2002, 2009), ('Audi', 'A3', 2003, 2012)], None),
    'Pllaka Frenash': ('Frenat', False, [
        ('Volkswagen', 'Golf', 2003, 2008), ('Volkswagen', 'Passat', 2005, 2010),
        ('Opel', 'Astra', 2004, 2010), ('Ford', 'Focus', 2005, 2011)],
        {'description': 'Pllaka frenash për boshtin e përparmë, kualitet i lartë.', 'price': 35, 'stock': 12}),
    'Filteri i ajrit': ('Filtrat', False, [
        ('Volkswagen', 'Golf', 2003, 2008), ('Volkswagen', 'Polo', 2002, 2009),
        ('Renault', 'Clio', 2005, 2012)],
        {'description': 'Filter ajri për motor, ndërrohet çdo 15 000 km.', 'price': 15, 'stock': 20}),
}


class Command(BaseCommand):
    help = 'Shton kategori, marka/modele vetura dhe lidh produktet ekzistuese me to (idempotent).'

    def handle(self, *args, **options):
        for make_name, models in CARS.items():
            make, _ = CarMake.objects.get_or_create(name=make_name)
            for m in models:
                CarModel.objects.get_or_create(make=make, name=m)

        for name, (cat, universal, compat, extra) in PRODUCTS.items():
            category, _ = Category.objects.get_or_create(name=cat)
            product = Product.objects.filter(name=name).first()
            if product is None and extra:
                product = Product.objects.create(
                    name=name, description=extra['description'], price=extra['price'],
                    quantity_in_stock=extra['stock'])
            if product is None:
                continue
            product.category, product.is_universal = category, universal
            product.save()
            for make_name, model_name, y1, y2 in compat:
                model = CarModel.objects.get(make__name=make_name, name=model_name)
                Compatibility.objects.get_or_create(
                    product=product, car_model=model, defaults={'year_from': y1, 'year_to': y2})
        self.stdout.write(self.style.SUCCESS('U shtuan të dhënat demo.'))
