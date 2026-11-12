from django.conf import settings
from django.utils import translation

SUPPORTED = {code for code, _ in settings.LANGUAGES}


class LanguageMiddleware:
    """Aktivizon gjuhën e ruajtur në cookie (sq ose en).

    Dallim nga LocaleMiddleware i Django: nuk e merr gjuhën nga shfletuesi,
    pra dyqani hapet gjithmonë në Shqip derisa klienti të shtypë flamurin e Anglisë.
    Cookie vendoset nga view-ja e gatshme django.views.i18n.set_language.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        if lang not in SUPPORTED:
            lang = settings.LANGUAGE_CODE
        translation.activate(lang)
        request.LANGUAGE_CODE = lang
        response = self.get_response(request)
        response.headers.setdefault('Content-Language', lang)
        return response
