"""
Logjika e chatbot-it.

Parimi kryesor: produktet vijnë GJITHMONË nga databaza. Modeli i AI-së (Groq)
përdoret vetëm për 2 gjëra:
  1. të kuptojë çfarë po kërkon klienti (marka, modeli, viti, pjesa),
  2. të shkruajë një përgjigje të shkurtër bazuar në produktet që gjeti DB.
Çdo emër marke/modeli që kthen AI-ja verifikohet kundrejt DB-së, dhe kartat e
produkteve ndërtohen nga rezultatet e DB-së, jo nga teksti i AI-së.
Nëse nuk ka çelës API (ose Groq nuk përgjigjet), përdoret një analizues me rregulla.
"""
import json
import re
import unicodedata
import urllib.error
import urllib.request

from django.conf import settings
from django.urls import reverse
from django.utils.translation import get_language, gettext as _

from .models import CarMake, CarModel, Category, Product

MAX_RESULTS = 6

# fjalë që nuk e përshkruajnë pjesën e kërkuar
STOPWORDS = {
    'pjese', 'pjeset', 'veture', 'vetura', 'vetur', 'makine', 'makina', 'makin',
    'duhen', 'duhet', 'dua', 'kam', 'nevoje', 'per', 'ndonje', 'gjej', 'gjeni',
    'mund', 'shfaq', 'tregom', 'tregoni', 'ju', 'lutem', 'tung', 'pershendetje',
    'cfare', 'cilat', 'viti', 'modeli', 'marka', 'ndihme', 'kerkoj',
    # anglisht
    'need', 'want', 'looking', 'find', 'help', 'please', 'show', 'parts', 'part',
    'with', 'that', 'this', 'have', 'does', 'fit', 'fits', 'year', 'model', 'make',
    'hello', 'what', 'which', 'something', 'some', 'good',
}
# sinonime (anglisht / fjalë të zakonshme) -> rrënja që shfaqet në katalog
SYNONYMS = {
    'brake': 'frena', 'brakes': 'frena', 'battery': 'bater', 'akumulator': 'bater',
    'akumulatori': 'bater', 'oil': 'vaj', 'engine': 'motor', 'belt': 'rrip',
    'chain': 'zingjir', 'filter': 'filter', 'pads': 'pllak', 'discs': 'disq',
    'pad': 'pllak', 'disc': 'disq', 'disk': 'disq', 'rotor': 'disq', 'rotors': 'disq',
    'spark': 'kande', 'plug': 'kande', 'plugs': 'kande', 'sparkplug': 'kande',
    'shock': 'amort', 'shocks': 'amort', 'absorber': 'amort', 'suspension': 'pezul',
    'light': 'llamb', 'lights': 'llamb', 'bulb': 'llamb', 'bulbs': 'llamb',
    'lamp': 'llamb', 'headlight': 'llamb', 'headlights': 'llamb', 'lighting': 'ndric',
    'timing': 'distr', 'air': 'ajri', 'cabin': 'kabin', 'pollen': 'kabin',
}


def normalize(text):
    text = unicodedata.normalize('NFKD', (text or '').lower())
    return ''.join(c for c in text if not unicodedata.combining(c))


def _tokens(text):
    return re.findall(r'[a-z0-9]+', normalize(text))


# ---------------------------------------------------------------- kuptimi
def _vehicle_from_text(text):
    """Gjen modelin/markën/vitin në tekst duke krahasuar me DB."""
    norm = ' ' + ' '.join(_tokens(text)) + ' '
    found = {'make': None, 'model': None, 'year': None}
    year = re.search(r'\b(19[89]\d|20[0-4]\d)\b', norm)
    if year:
        found['year'] = int(year.group(1))
    for m in sorted(CarModel.objects.select_related('make'), key=lambda x: -len(x.name)):
        if f" {normalize(m.name)} " in norm:
            found['model'], found['make'] = m, m.make
            break
    if not found['make']:
        for mk in CarMake.objects.all():
            if f" {normalize(mk.name)} " in norm:
                found['make'] = mk
                break
    return found


def understand_rules(messages):
    """Analizues pa AI: lexon mesazhet e klientit, më i fundit mposht më të vjetrin."""
    state = {'make': None, 'model': None, 'year': None, 'keywords': ''}
    for text in messages:
        v = _vehicle_from_text(text)
        for key in ('make', 'model', 'year'):
            if v[key]:
                state[key] = v[key]
        if v['model']:
            state['make'] = v['model'].make
    # fjalët kyçe vetëm nga mesazhi i fundit
    state['keywords'] = messages[-1] if messages else ''
    return state


def _by_name(qs, name):
    name = normalize(name or '')
    if not name:
        return None
    for obj in qs:
        if normalize(obj.name) == name:
            return obj
    return None


def understand_ai(messages):
    """Kërkon nga Groq një JSON me markë/model/vit/pjesë; verifikohet kundrejt DB."""
    makes = list(CarMake.objects.all())
    models_ = list(CarModel.objects.select_related('make'))
    system = (
        "Ti nnxjerr kërkesën e klientit të një dyqani pjesësh këmbimi. "
        "Kthe VETËM JSON me çelësat: make, model, year, part. "
        "make dhe model duhet të jenë saktësisht nga lista më poshtë ose null. "
        "year është numër ose null. part është fjala/at për pjesën, GJITHMONË në shqip sipas katalogut "
        "(p.sh. 'frena', 'bateri', 'filter vaji', 'kandela', 'amortizator', 'llambë', 'rrip'), edhe nëse klienti shkruan në anglisht, ose null. "
        "Përdor edhe mesazhet e mëparshme të bisedës nëse klienti nuk i përsërit të dhënat.\n"
        f"Markat: {', '.join(m.name for m in makes)}\n"
        f"Modelet: {', '.join(f'{m.make.name} {m.name}' for m in models_)}"
    )
    conv = [{'role': 'system', 'content': system}] + messages
    raw = _groq(conv, json_mode=True)
    if raw is None:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    state = {'make': None, 'model': None, 'year': None, 'keywords': data.get('part') or ''}
    model = _by_name(models_, data.get('model'))
    if model and data.get('make'):
        mk = _by_name(makes, data.get('make'))
        if mk and mk != model.make:       # model i një marke tjetër -> jo i besueshëm
            model = next((m for m in models_ if m.make == mk and normalize(m.name) == normalize(model.name)), None)
    if model:
        state['model'], state['make'] = model, model.make
    else:
        state['make'] = _by_name(makes, data.get('make'))
    try:
        year = int(data.get('year'))
        if 1950 <= year <= 2100:
            state['year'] = year
    except (TypeError, ValueError):
        pass
    return state


# ---------------------------------------------------------------- kërkimi
def _stems(text):
    stems = []
    for tok in _tokens(text):
        tok = SYNONYMS.get(tok, tok)
        if len(tok) >= 4 and tok not in STOPWORDS and not tok.isdigit():
            stems.append(tok[:5])
    return stems


def find_products(state):
    """Kthen (lista e produkteve nga DB, a ka kërkesë për pjesë)."""
    qs = Product.objects.search(
        make=state['make'].id if state['make'] else None,
        model=state['model'].id if state['model'] else None,
        year=state['year'],
    ).select_related('category')
    vehicle_words = set()
    for obj in (state['make'], state['model']):
        if obj:
            vehicle_words.update(_tokens(obj.name))
    stems = [s for s in _stems(state['keywords']) if s not in {w[:5] for w in vehicle_words}]
    products = list(qs)
    if not stems:
        return products[:MAX_RESULTS], False
    scored = []
    for p in products:
        hay = normalize(f"{p.name} {p.category.name if p.category else ''} {p.description}")
        score = sum(1 for s in set(stems) if s in hay)
        if score:
            scored.append((score, p))
    scored.sort(key=lambda t: (-t[0], not t[1].in_stock, t[1].name))
    return [p for _, p in scored[:MAX_RESULTS]], True


def serialize(products):
    return [{
        'id': p.id,
        'name': p.name,
        'price': f"{p.price:.2f}",
        'category': p.category.name if p.category else '',
        'in_stock': p.in_stock,
        'url': reverse('product_detail', args=[p.id]),
        'image': p.image.url if p.image else '',
    } for p in products]


# ---------------------------------------------------------------- përgjigjja
def _vehicle_label(state):
    parts = []
    if state['model']:
        parts.append(str(state['model']))
    elif state['make']:
        parts.append(state['make'].name)
    if state['year']:
        parts.append(str(state['year']))
    return ' '.join(parts)


def template_reply(state, products, has_part):
    car = _vehicle_label(state)
    if products:
        names = ', '.join(f"{p.name} ({p.price:.2f} €)" for p in products[:3])
        if car and has_part:
            return _("Për %(car)s i gjeta këto pjesë në dyqan: %(names)s. Shiko kartat më poshtë.") % {'car': car, 'names': names}
        if car:
            return _("Këto pjesë i përshtaten %(car)s. Më trego cilën pjesë të duhet (p.sh. frena, filter, bateri) që ta ngushtoj.") % {'car': car}
        return _("Gjeta këto produkte: %(names)s. Nëse më thua markën, modelin dhe vitin e veturës, i filtroj sipas makinës tënde.") % {'names': names}
    if has_part and car:
        return _("Nuk gjeta në dyqan asnjë pjesë të tillë për %(car)s. Provo një pjesë tjetër ose kontakto stafin.") % {'car': car}
    if has_part:
        return _("Nuk gjeta asnjë produkt që përputhet me kërkesën. Provo me një fjalë tjetër (p.sh. frena, bateri, filter).")
    return _("Përshëndetje! Më trego markën, modelin, vitin e veturës dhe pjesën që të duhet, p.sh. “më duhen frena për Golf, 2006”.")


def ai_reply(state, products, has_part, messages):
    car = _vehicle_label(state) or 'not specified'
    lang = 'Albanian' if (get_language() or 'sq').startswith('sq') else 'English'
    if products:
        listing = '\n'.join(
            f"- {p.name} | category: {p.category.name if p.category else '-'} | "
            f"{p.price:.2f} EUR | {'in stock' if p.in_stock else 'out of stock'}" for p in products)
    else:
        listing = '(no product was found in the database)'
    system = (
        "You are the assistant of the AutoParts car-parts shop. "
        f"Always reply in {lang}, briefly and in a friendly tone. "
        "You may mention ONLY the products in the list below, with their exact names and prices; "
        "never invent products, prices, stock or compatibility. If the list is empty, say nothing was found. "
        "If the customer has not given the car (make, model, year) or the part, ask for what is missing. "
        "Do not repeat the whole list: product cards are shown automatically below your answer. "
        "Maximum 3 sentences.\n"
        f"Customer's car: {car}\nProducts from the database:\n{listing}"
    )
    return _groq([{'role': 'system', 'content': system}] + messages)


# ---------------------------------------------------------------- Groq
def _groq(messages, json_mode=False):
    key = getattr(settings, 'GROQ_API_KEY', '')
    if not key:
        return None
    body = {
        'model': settings.GROQ_MODEL,
        'messages': messages,
        'temperature': 0.2,
        'max_tokens': 300,
    }
    if json_mode:
        body['response_format'] = {'type': 'json_object'}
    req = urllib.request.Request(
        settings.GROQ_API_URL,
        data=json.dumps(body).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {key}',
                 'User-Agent': 'autoparts-chatbot/1.0'},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
        return data['choices'][0]['message']['content'].strip()
    except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError):
        return None


# ---------------------------------------------------------------- hyrja
def answer(message, history):
    """history: listë {role: user|assistant, content}; kthen dict për JSON."""
    history = [h for h in history[-6:]
               if h.get('role') in ('user', 'assistant') and isinstance(h.get('content'), str)]
    history = [{'role': h['role'], 'content': h['content'][:500]} for h in history]
    messages = history + [{'role': 'user', 'content': message}]
    user_texts = [m['content'] for m in messages if m['role'] == 'user']

    state = understand_ai(messages)
    used_ai = state is not None
    if state is None:
        state = understand_rules(user_texts)
    products, has_part = find_products(state)

    reply = ai_reply(state, products, has_part, messages) if used_ai else None
    if not reply:
        reply = template_reply(state, products, has_part)
    return {'reply': reply, 'products': serialize(products), 'used_ai': used_ai}
