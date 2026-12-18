# XFlow-anlægskartotek

[**Formål**](#formål) | [**Dataflow**](#dataflow) | [**Funktioner**](#funktioner) | [**Afhængigheder og konfiguration**](#afhængigheder-og-konfiguration) | [**Udvikling**](#udvikling)

## Formål

XFlow-anlægskartotek er en webapplikation til at koordinere den årlige ajourføring af kommunens anlægskartotek og leasingaftaler. Den samler administration af regnskabsår, import af anlægsdata, indberetninger fra afdelinger, faglig gennemgang og eksport af godkendte ændringer.

Applikationen består af en Vue/Vuetify-brugerflade og en Flask-backend med en PostgreSQL-database. E-mail bruges til at sende invitationer til afdelingerne; selve indberetningen foregår i XFlow eller manuelt gennem appen, hvis ikke afdelingen skal modtage formularen.

## Dataflow

Anlægskartotek importeres → afdelinger inviteres til XFlow → XFlow-indberetninger modtages / Manuelle indberetninger registreres → indberetninger knyttes til afdelinger → ændringer gennemgås og godkendes → godkendte ændringer eksporteres til Excel.

## Funktioner

- **Regnskabsår:** Opret år, angiv startdato og frist, og styr årsrundens status fra kladde til aktiv, pause eller afsluttet.
- **Import af anlægskartotek:** Upload en `.xlsx`-fil, se importresultatet, og vælg en gennemført import som grundlag for årsrunden.
- **Afdelinger og invitationer:** Administrér afdelingernes kontaktoplysninger og håndteringsform. Send invitationer med link til XFlow-formularen.
- **Indberetninger:** Modtag indberetninger fra XFlow. Indberetninger, der ikke automatisk kan knyttes til en afdeling, kan matches manuelt i appen.
- **Gennemgang:** Se, ret og behandl indberettede ændringer, herunder anskaffelser, afhændelser, forbedringer og leasingaftaler. Ændringer kan godkendes, afvises eller sættes til mangler afklaring, indtil økonomimedarbejderen har fået de rette informationer.
- **Eksport:** Download de godkendte ændringer for et regnskabsår som Excel.

## Afhængigheder og konfiguration

Applikationen benytter:

- **PostgreSQL** til vedvarende data om regnskabsår, importer, afdelinger, indberetninger og ændringer.
- **XFlow** til afdelingernes indberetninger. Backend modtager indberetninger på `POST /api/xflow-anlaeg`.
- **SMTP** til udsendelse af invitationsmails.

Konfiguration læses fra miljøvariabler. Ved lokal udvikling kan de sættes i en `.env`-fil i projektroden. Udfyld kun de værdier, der passer til det miljø, du bruger.

| Variabel | Beskrivelse |
|---|---|
| `FLASK_ENV` | `dev` eller `prod`; standard er `dev`. |
| `DEBUG` | Aktiverer Flask-debug; standard er `False`. |
| `PORT` | Backendens port; standard er `8080`. |
| `XFLOW_ANLAEGSKARTOTEK_DB_TYPE` | Databasetype; standard er `postgres`. |
| `XFLOW_ANLAEGSKARTOTEK_DB_HOST` | Databasevært. |
| `XFLOW_ANLAEGSKARTOTEK_DB_NAME` | Databasenavn. |
| `XFLOW_ANLAEGSKARTOTEK_DB_USERNAME` | Databasebruger. |
| `XFLOW_ANLAEGSKARTOTEK_DB_PASSWORD` | Databaseadgangskode. |
| `XFLOW_ANLAEGSKARTOTEK_DB_PORT` | Databaseport; valgfri. |
| `XFLOW_URL` | Link til XFlow-formularen, som indsættes i invitationsmails. |
| `SMTP_SERVER` | SMTP-server til udsendelse af e-mails. |
| `SMTP_PORT` | SMTP-port; standard er `25`. |
| `SMTP_SENDER` | Afsenderadresse for e-mails. |
| `EMAIL_SENDER_NAME`, `EMAIL_TITLE`, `EMAIL_DEPARTMENT`, `EMAIL_ADDRESS`, `EMAIL_POSTAL_CODE`, `EMAIL_PHONE`, `EMAIL_CONTACT_EMAIL`, `EMAIL_WEBSITE` | Kontakt- og signaturoplysninger i invitationsmails. |

Databaseoplysninger og andre hemmeligheder skal leveres via miljøet eller en godkendt secret store og må ikke committes.

### Opgradering af eksisterende database

Før denne version startes mod en eksisterende PostgreSQL-database, skal
applikationen stoppes og databasen sikkerhedskopieres. Kør derefter migreringen
med en databasebruger, der ejer tabellerne:

```bash
psql -X -v ON_ERROR_STOP=1 -h "$XFLOW_ANLAEGSKARTOTEK_DB_HOST" -U "$XFLOW_ANLAEGSKARTOTEK_DB_USERNAME" -d "$XFLOW_ANLAEGSKARTOTEK_DB_NAME" -f backend/migrations/001_review_schema.sql
```

Angiv eventuelt port via `PGPORT` og adgangskode via en sikker PostgreSQL-konfiguration
som `.pgpass`. Kontrollér, at migreringen er gennemført uden fejl, før den nye
version startes. Den kan køres igen, og eksisterende reviewdata bevares.

## Udvikling

### Lokal kørsel

1. Opret og aktivér et virtuelt miljø fra projektroden:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   På Linux/macOS aktiveres miljøet med `source .venv/bin/activate`.

2. Installér backend-afhængigheder:

   ```bash
   pip install -r requirements.txt -r requirements-dev.txt
   ```

3. Sørg for, at PostgreSQL kører, og sæt de relevante miljøvariabler fra tabellen ovenfor.

4. Start backend fra projektroden:

   ```bash
   python backend/main.py
   ```

5. Start frontend i en separat terminal:

   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

   Vite starter udviklingsserveren og videresender `/api`-kald til backend på `http://127.0.0.1:8080`.

### Docker

Docker-imaget bygger Vue-brugerfladen og starter Flask-backenden med Gunicorn. Opret først en `.env`-fil med database-, XFlow- og e-mailkonfigurationen, og kør derefter:

```bash
docker build -t xflow-anlaegskartotek:local .
docker run --rm -p 8080:8080 --env-file .env xflow-anlaegskartotek:local
```

### Test og kvalitet

Kør backend-tests med Pytest:

```bash
pytest
```

Kør Flake8 og isort efter behov:

```bash
flake8
isort .
```

### Centrale API-endpoints

- `GET /api/annual-rounds` og `POST /api/annual-rounds` – hent og opret regnskabsår.
- `PATCH /api/annual-rounds/<id>` – opdatér regnskabsårets datoer.
- `POST /api/annual-rounds/<id>/activate`, `/pause`, `/resume` og `/complete` – styr regnskabsårets status.
- `POST /api/annual-rounds/<id>/imports` – upload anlægskartotek; `GET` på samme sti viser importer.
- `POST /api/annual-rounds/<id>/xflow-invitations` – send invitationer; `GET` på `/xflow-invitations/preview` viser en forhåndsvisning.
- `POST /api/xflow-anlaeg` – modtag en indberetning fra XFlow.
- `GET /api/annual-rounds/<id>/unmatched-submissions` – vis indberetninger uden afdelingsmatch.
- `POST /api/xflow-reports/<id>/confirm` – knyt en indberetning til en afdeling.
- `GET /api/annual-rounds/<id>/reported-changes` – hent ændringer; `POST` på samme sti opretter en manuel ændring.
- `GET /api/annual-rounds/<id>/approved-changes.xlsx` – download godkendte ændringer.
- `GET /healthz` og `GET /metrics` – healthcheck og Prometheus-metrics.