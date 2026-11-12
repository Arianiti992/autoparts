import random

from django.core.management.base import BaseCommand

from shop.models import CarMake, CarModel, Category, Compatibility, Product

# marka -> (shkurtesa në emër, shumëzuesi i çmimit)
BRANDS = {
    'Volkswagen': ('VW', 1.00),
    'Audi': ('Audi', 1.20),
    'BMW': ('BMW', 1.30),
    'Mercedes-Benz': ('Mercedes', 1.40),
    'Opel': ('Opel', 0.90),
    'Ford': ('Ford', 0.95),
    'Renault': ('Renault', 0.88),
    'Toyota': ('Toyota', 1.05),
}

# modelet (tipet) e secilës markë me vitet e prodhimit (prej, deri)
MODELS = {
    'Volkswagen': {'Golf': (1998, 2013), 'Passat': (2000, 2014), 'Polo': (2001, 2017),
                   'Tiguan': (2007, 2022), 'Jetta': (2005, 2018), 'Touran': (2003, 2015)},
    'Audi': {'A3': (2003, 2020), 'A4': (2000, 2015), 'A5': (2007, 2020),
             'A6': (1998, 2018), 'Q3': (2011, 2022), 'Q5': (2008, 2022)},
    'BMW': {'3 Series': (1998, 2018), '5 Series': (2003, 2017), '1 Series': (2004, 2019),
            '7 Series': (2001, 2015), 'X3': (2003, 2017), 'X5': (2000, 2018)},
    'Mercedes-Benz': {'C-Class': (2000, 2014), 'E-Class': (2002, 2016), 'A-Class': (1998, 2018),
                      'S-Class': (1998, 2020), 'ML-Class': (1998, 2015), 'GLC': (2015, 2022)},
    'Opel': {'Astra': (1998, 2015), 'Corsa': (2000, 2014), 'Insignia': (2008, 2017),
             'Zafira': (1999, 2014), 'Vectra': (1996, 2008), 'Mokka': (2012, 2020)},
    'Ford': {'Focus': (1998, 2018), 'Fiesta': (2002, 2017), 'Mondeo': (1996, 2014),
             'Kuga': (2008, 2022), 'C-Max': (2003, 2019), 'Transit': (2000, 2022)},
    'Renault': {'Clio': (1998, 2019), 'Megane': (1996, 2022), 'Laguna': (1996, 2015),
                'Captur': (2013, 2022), 'Kangoo': (1998, 2021), 'Scenic': (1996, 2016)},
    'Toyota': {'Corolla': (2002, 2018), 'Yaris': (1999, 2020), 'Avensis': (1998, 2018),
               'RAV4': (1994, 2022), 'Auris': (2007, 2018), 'Hilux': (1998, 2022)},
}

# (pjesa, kategoria, çmimi bazë, përshkrimi, fotoja ekzistuese)
PARTS = [
    ('Disqe Frenash', 'Frenat', 62, 'Disqe frenash të ventiluara për boshtin e përparmë. Ndalim i sigurt dhe i qëndrueshëm.', 'products/istockphoto-183034022-612x612.webp'),
    ('Pllaka Frenash', 'Frenat', 34, 'Set pllakash frenash me ndjeshmëri të ulët ndaj zhurmës dhe ndotjes me pluhur.', ''),
    ('Filter Vaji', 'Filtrat', 12, 'Filter vaji motori me mbulesë të fortë; ndërrohet bashkë me vajin.', 'products/download.jpg'),
    ('Filter Ajri', 'Filtrat', 16, 'Filter ajri për motor, rrit efikasitetin e djegies dhe mbron motorin.', ''),
    ('Filter Kabine', 'Filtrat', 14, 'Filter me karbon aktiv për kabinën, pastron ajrin e klimës.', ''),
    ('Bateri 60Ah', 'Bateritë', 82, 'Bateri 12V 60Ah me korrent startimi të lartë, pa mirëmbajtje.', 'products/Car_Battery_1200px.jpg'),
    ('Rrip Distribucioni', 'Motori', 58, 'Rrip distribucioni me përforcim, ndërrohet sipas kilometrazhit të prodhuesit.', 'products/F4750692-01.webp'),
    ('Set Kandelash', 'Motori', 28, 'Set me 4 kandela ndezjeje për ndezje të qëndrueshme dhe konsum më të ulët.', ''),
    ('Amortizator i Përparmë', 'Pezullimi', 74, 'Amortizator i përparmë me gaz, siguron stabilitet dhe rehati në drejtim.', ''),
    ('Llambë Kryesore H7', 'Ndriçimi', 18, 'Set 2 llambash H7 me ndriçim të shtuar, të përshtatshme për dritat kryesore.', ''),
]


class Command(BaseCommand):
    help = 'Shton modelet e veturave dhe 10 produkte për secilën markë, të lidhura me çdo model e vit (idempotent).'

    def handle(self, *args, **options):
        rng = random.Random(42)
        created = 0
        for make_name, (short, mult) in BRANDS.items():
            make = CarMake.objects.filter(name=make_name).first()
            if not make:
                self.stdout.write(self.style.WARNING(f'Marka {make_name} nuk ekziston, u kalua.'))
                continue
            ranges = MODELS.get(make_name, {})
            for model_name in ranges:
                CarModel.objects.get_or_create(make=make, name=model_name)
            models = list(CarModel.objects.filter(make=make))
            for part, cat_name, base, desc, image in PARTS:
                category, _ = Category.objects.get_or_create(name=cat_name)
                name = f'{part} {short}'
                product, was_new = Product.objects.get_or_create(name=name, defaults={
                    'description': f'{desc} Për veturat {make_name}.',
                    'price': round(base * mult, 2),
                    'quantity_in_stock': rng.randint(3, 25),
                    'category': category,
                    'image': image,
                })
                if was_new:
                    created += 1
                for m in models:
                    y1, y2 = ranges.get(m.name, (None, None))
                    # çdo produkt përshtatet me çdo model dhe çdo vit të prodhimit të tij
                    Compatibility.objects.update_or_create(
                        product=product, car_model=m, defaults={'year_from': y1, 'year_to': y2})
        self.stdout.write(self.style.SUCCESS(f'U shtuan {created} produkte të reja.'))
