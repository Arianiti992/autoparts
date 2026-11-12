from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Diagnostikon dhe provon dërgimin e emailit (python manage.py check_email).'

    def handle(self, *args, **options):
        env = settings.BASE_DIR / '.env'
        self.stdout.write(f'Folderi i projektit: {settings.BASE_DIR}')
        self.stdout.write(f'Skedari .env: {"U GJET" if env.exists() else "NUK U GJET (krijoje këtu si .env)"}')
        self.stdout.write(f'EMAIL_HOST_USER: {settings.EMAIL_HOST_USER}')
        pw = settings.EMAIL_HOST_PASSWORD
        self.stdout.write(f'EMAIL_HOST_PASSWORD: {"vendosur (%d shkronja)" % len(pw) if pw else "BOS"}')
        self.stdout.write(f'Porti: {settings.EMAIL_PORT}  SSL: {settings.EMAIL_USE_SSL}  TLS: {settings.EMAIL_USE_TLS}')
        self.stdout.write(f'Backend: {settings.EMAIL_BACKEND}')
        if not settings.EMAIL_IS_REAL:
            self.stdout.write(self.style.ERROR(
                'EMAIL_HOST_PASSWORD është bosh, ndaj emailet shfaqen vetëm në terminal. '
                'Vendose te .env (pa hapësira rreth shenjës =) dhe rinis serverin.'))
            return
        if len(pw) != 16:
            self.stdout.write(self.style.WARNING('App password i Gmail zakonisht ka 16 shkronja.'))
        try:
            send_mail('Test AutoParts', 'Emaili funksionon.', None, [settings.OWNER_EMAIL])
        except Exception as e:  # noqa: BLE001
            self.stdout.write(self.style.ERROR(f'DËSHTOI: {type(e).__name__}: {e}'))
        else:
            self.stdout.write(self.style.SUCCESS(f'U dërgua te {settings.OWNER_EMAIL}. Kontrollo Inbox/Spam.'))
