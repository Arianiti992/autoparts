"""Dërgimi i emaileve: kodi i verifikimit dhe njoftimet për pronarin."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils.translation import gettext as _

log = logging.getLogger(__name__)


def send_verification_code(email, code):
    """Dërgon kodin 6-shifror; ngre përjashtim nëse dërgimi dështon."""
    send_mail(
        _('Kodi i verifikimit AutoParts'),
        _('Kodi yt i verifikimit është: %(code)s\n\nKodi vlen %(n)s minuta. Nëse nuk e ke kërkuar ti, injoroje këtë email.')
        % {'code': code, 'n': settings.VERIFY_CODE_MINUTES},
        None, [email])


def notify_owner(subject, body, reply_to=None):
    """Njofton pronarin (OWNER_EMAIL); nuk e prish faqen nëse emaili dështon."""
    try:
        from django.core.mail import EmailMessage
        EmailMessage(subject, body, None, [settings.OWNER_EMAIL],
                     reply_to=[reply_to] if reply_to else None).send()
    except Exception:  # noqa: BLE001 - faqja duhet të vazhdojë edhe pa email
        log.exception('Njoftimi me email dështoi')
