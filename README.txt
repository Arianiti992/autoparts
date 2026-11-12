AUTOPARTS - dyqan online per pjese kembimi (Django)

NISJA E SHPEJTE (Windows)
  1. Zhzipo folderin.
  2. Kliko dyfish start.bat (krijon venv, instalon gjerat e nevojshme, nis serverin).
  3. Hap http://127.0.0.1:8000/ ne shfletues.

NISJA ME CMD
  cd autoparts_fresh
  py -m venv venv
  venv\Scripts\activate
  pip install -r requirements.txt
  python manage.py migrate
  python manage.py runserver

LLOGARIA E ADMINIT (e krijuar ne kete kopje)
  username:     admin
  fjalekalimi:  Admin@2026
  Ndryshoje pas hyrjes: python manage.py changepassword admin
  Nese e harron: python manage.py changepassword admin   (vendos nje te re)

ADRESAT
  /          kyqja per klientet
  /signup/   regjistrimi
  /panel/    paneli i adminit (produkte, stok, porosi)
  /admin/    Django Admin (kategori, marka, modele)

CHATBOT ME GROQ (opsional)
  copy .env.example .env  dhe shkruaj GROQ_API_KEY=celesi_yt  (celes falas nga console.groq.com)
  Pa celes, chatbot-i punon me rregulla dhe prape merr produktet nga databaza.

PRODUKTE SHTESE (10 per secilen marke)
  Jane shtuar tashme ne db.sqlite3. Per ti shtuar ne nje databaze ekzistuese:
  python manage.py seed_products   (mund te ekzekutohet disa here, nuk dyfishon)

TESTET
  python manage.py test shop

STRUKTURA
  manage.py            hyrja e projektit
  autoparts/           konfigurimi (settings, urls)
  shop/                aplikacioni: models, views, forms, services, chatbot, templates, static, tests
  media/products/      fotot e produkteve
  db.sqlite3           databaza (88 produkte, kategori, marka/modele, 1 admin)


--- TEMA DHE GJUHA ---
* Butoni i hënës/diellit (lart, në menu) ndërron mes light dhe dark; zgjedhja ruhet në shfletues.
* Flamuri shqiptar / britanik ndërron gjuhën (shqip / anglisht); zgjedhja ruhet në cookie.
* Përkthimet janë te locale/en/LC_MESSAGES/django.po. Pas çdo ndryshimi ekzekuto:
      python compile_messages.py
  (nuk nevojitet GNU gettext). Emrat/përshkrimet e produkteve në databazë mbeten siç i ke shkruar.


--- EMAIL (kod verifikimi + njoftime) ---
1. Kopjo .env.example si .env (pranë manage.py).
2. Krijo "App password" te Gmail (myaccount.google.com/apppasswords, duhet verifikim në 2 hapa)
   dhe vendose te EMAIL_HOST_PASSWORD (pa hapësira). EMAIL_HOST_USER është Gmail-i nga ku dërgohen emailet.
3. Rinis serverin. Te signup, kodi 6-shifror dërgohet te emaili që shkruan përdoruesi (vlen 10 minuta).
4. Review-t dhe mesazhet e faqes Kontakt vijnë te OWNER_EMAIL (arianitsyla65@gmail.com).
Pa EMAIL_HOST_PASSWORD emailet nuk dërgohen, shfaqen në terminal (kodi del aty gjatë testimit).
Nëse del "Connection unexpectedly closed": vendos EMAIL_USE_SSL=1 te .env ose çaktivizo përkohësisht antivirusin.

--- VETURAT ---
python manage.py seed_products shton 6 modele për çdo markë (48 modele) dhe lidh çdo produkt me çdo model
për çdo vit prodhimi të tij. Mund ta ekzekutosh sa herë, nuk dyfishon asgjë.

Diagnostikim email: python manage.py check_email  (tregon çfarë po lexon projekti nga .env dhe provon një dërgim).
