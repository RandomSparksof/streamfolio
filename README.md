# StreamFolio

StreamFolio combines a private watchlist and viewing log, three discovery modes, and streaming subscription costs and upcoming renewals. The signed-in web app uses Django sessions. The watch-history API also supports JWT.

## Run locally

Requires Python 3.12 (tested) and pip. SQLite is used by default.

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python manage.py migrate
    python manage.py runserver

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`.

Open http://127.0.0.1:8000/. Beta sign-up is invite-only by default. Generate a local invitation using the command below, or run `BETA_INVITE_ONLY=false python manage.py runserver` for synthetic testing of open signup and the demo catalog. In open local mode, set your genres to `Sci-fi` in Settings and try Discover. Each account sees only its own records.

| Route | Purpose |
| --- | --- |
| `/`, `/signup/`, `/login/` | Public homepage and account entry |
| `/dashboard/` | Watchlist and viewing counts, continue watching, renewals |
| `/dashboard/discover/` | Exact match, slight exploration, broad exploration |
| `/dashboard/history/` | Private watch records with manual entry, state, progress, search, filters and sorting |
| `/dashboard/subscriptions/` | Private recurring spend and renewal dates |
| `/dashboard/settings/` | Preferred genres and region |
| `/api/watch-history/` | Watch CRUD for the authenticated account |
| `/api/users/` | Account registration and self-service |
| `/api/token/`, `/api/token/refresh/` | JWT sign-in and refresh |

## Data and access

The existing `core.User` and `WatchHistory` tables are reused. Migration 0004 adds status and optional season, episode and resume-minute fields, plus owner-linked preferences and subscriptions. Existing rows derive status from the earlier Watch Later flag until edited. Watch-history writes always use the authenticated account. The users endpoint limits existing records to the current account. During the beta, account creation is limited to invited emails via the web form. The API cannot create beta accounts. In open local mode, anonymous writes are limited to registration. Public demo cards use fictional data.

Renewals are manual dates and appear in-app for the next 30 days. Monthly equivalent is the annualized spend divided by 12. Each currency is reported separately and unknown prices are excluded. Viewing comparisons count completed entries for a matching service over 30 days.

Discovery is deterministic and uses a fictional catalog with example ratings and service groupings. Unknown availability is shown for the selected region. Settings or existing genres inform ranking. Manual tracking works without provider credentials. Live lookup, automatic sync, CSV import, outbound reminders, and sharing are future work.

## Research and implementation decisions

| Decision | Evidence and implication |
| --- | --- |
| Start with the watch log and renewals as the landing-page lead | JustWatch already offers season progress and provider-aware discovery, Trakt exposes watch history and scrobbling for authorized integrations, and Rocket Money handles general recurring bills. StreamFolio's positioning hypothesis is the link between logged viewing and streaming-specific costs. Validate this with users before drawing demand or pricing conclusions. [JustWatch](https://support.justwatch.com/article/what-is-tv-show-tracking) · [Trakt](https://developer.trakt.tv/) · [Rocket Money](https://help.rocketmoney.com/en/articles/2185531-managing-your-bills-and-subscriptions) |
| Leave live catalog lookup gated | Watchmode documents country-level streaming sources, web links, metadata and image URLs. Free is 2,500 monthly credits with attribution and noncommercial use. Startup is listed at $349/month with 40,000 credits and app/episode deep links. Free non-image cache is limited to 30 days, paid cache requires current data while the subscription is active, and stored data must be cleared at termination. Confirm separate rights before using poster imagery. These terms make a no-key demo suitable for initial verification. [API](https://api.watchmode.com/docs) · [Plans](https://api.watchmode.com/pricing) · [Terms](https://api.watchmode.com/tc) |
| Use manual tracking while proving authorized imports | Netflix documents a downloadable CSV by profile. Trakt documents its own history and player-event API. Watchmode's catalog docs provide no consumer account-history endpoint. This review did not establish authorized automatic account sync for Netflix, Disney+ or Hulu. A future import should preview rows, make the account/profile explicit, validate dates and deduplicate. [Netflix](https://help.netflix.com/en/node/101917) · [Trakt](https://developer.trakt.tv/) · [Watchmode](https://api.watchmode.com/docs) |
| Extend Django in place and use a single origin | Render documents Django/Gunicorn, static serving and Postgres. A Netlify frontend can be hosted on its Free credit allowance, but the existing Django process still needs a separate host. A split adds a release surface and cross-origin configuration. Revisit when the frontend needs an independent release cycle. Render lists paid web compute from $7/month with database billed separately, and its free Postgres expires after 30 days. [Render Django](https://render.com/docs/deploy-django) · [Render hosting](https://render.com/hosting/django) · [Netlify Functions](https://www.netlify.com/platform/core/functions/) · [Netlify plans](https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/credit-based-pricing-plans/) |
| Keep discovery usable without an AI key | Simple rules can demonstrate all three modes through the same test fixture. Revisit model-assisted ranking or explanations once licensed catalog records are available and user tests identify a need. |

## Check, deploy and roll back

    python manage.py collectstatic --noinput
    python manage.py check
    python manage.py makemigrations --check --dry-run
    python manage.py test

For an isolated hosted preview, configure a separate Postgres database and staging service from this branch. Set `DEBUG=false`, `DJANGO_SECRET_KEY`, `DATABASE_URL`, and `ALLOWED_HOSTS`. Set `TRUST_HTTPS_PROXY=true` only behind a trusted proxy that sets the HTTPS header. Use `CSRF_TRUSTED_ORIGINS` if legitimate POST requests originate across trusted origins. Same-origin pages need no CORS configuration. See `.env.example` for names and sample syntax. Environment variables are read from the process environment.

Install dependencies and collect static assets at build time. Apply migrations once as a release step using `python manage.py migrate --noinput`, then serve with `gunicorn streamfolio.wsgi --bind 0.0.0.0:$PORT`. Verify HTTPS, static files, host settings, production security checks, private pages and account isolation against the staging database. The historical `render.yaml` uses an expiring free database and should be reviewed before application. Confirm the intended Render workspace and domain control before any production cutover. Preview checks used SQLite, so run the suite against staging Postgres before release. Before opening the beta, verify backups, account recovery email, and abuse controls at the edge.

Before applying migrations to an existing database, take a restorable snapshot and verify it in staging. If the release needs a rollback, use a known-good revision with owner-scoped access or route traffic to maintenance. Do not redeploy the original public dashboard. Preserve the database and leave additive schema in place if compatible. Reversing migration 0004 drops newly added tables and fields, so export or snapshot that data before a schema rollback.


## Beta operations

The private beta highlights streaming costs, renewals and recent viewing. Discover's fictional catalog is omitted from beta navigation. No real streaming or financial account connection is required.

1. Set `BETA_INVITE_ONLY=true` and use a dedicated Postgres database. Apply migrations through 0005. The temporary host supports `/health/` for uptime monitoring. If deployment injects `RENDER_EXTERNAL_HOSTNAME`, use that exact hostname in `ALLOWED_HOSTS` or pass it through when starting the app. Set the Render proxy trust flag only behind Render.
2. Configure `SUPPORT_EMAIL` and a verified `DEFAULT_FROM_EMAIL` address. On free Render, common SMTP ports are blocked, so use `RESEND_API_KEY` for the documented HTTPS backend. For hosts allowing SMTP, use the `EMAIL_HOST` settings instead. Send one consented test reset to a controlled mailbox and complete the link before sharing invitations. Local debug recovery prints the link to the development console. [Render SMTP limits](https://render.com/articles/can-i-send-email-over-smtp-from-render) · [Resend API](https://resend.com/docs/api-reference/emails/send-email)
3. Generate an invitation by connecting management commands to the beta database and running `python manage.py create_beta_invite viewer@example.test`. Send the public URL and unique code privately to that recipient. Codes expire after seven days by default and work once, for the bound email. Start with 5–10 intended viewers. Delete a synthetic test user's own account via Settings after hosted checks.
4. For a backup drill, restore a dedicated copy or branch, run a synthetic data read against it, then verify the primary remains unchanged. Confirm the restore retention on the current database plan. Run a second deploy and check that a test subscription and watch entry remain. Keep synthetic test records separate from actual beta feedback.
5. Use `python manage.py beta_report` for aggregate counts. The cohort is users with redeemed beta invitations. Activation counts current users with two or more subscriptions. Return activity counts an Overview visit on calendar days 1–7 after the first Overview visit. Renewal impact is optional self-reported feedback. Deleting an account removes its data and observations from these counts.

## Release calendar

The signed-in Calendar uses the [TVmaze streaming schedule](https://www.tvmaze.com/api#schedule) to show episodes by listed date and platform, with regional filtering and local time conversion. The selected region includes local premieres plus separately labeled global listings. Time is shown only when the source supplies both an airtime and a time-zone-aware timestamp. The default for North America is Central time, and users can select a different zone. Availability in a particular subscription or country may differ from a global listing. The tab works without a provider key and credits the source under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## Viewing history imports

After signing in, choose **Streaming services**. Users sign into a provider on its own site. StreamFolio can preview and import Netflix's profile viewing-activity CSV. For other listed providers, use a UTF-8 CSV prepared with `Title,Date` (ISO dates). A file can contain up to 5,000 rows and must be under 2 MB. The raw CSV is discarded after parsing. A private in-memory preview expires after 15 minutes. Confirmed rows are private to the current account. Repeated imports deduplicate by service, normalized title, and day, so repeated views of the same title on the same day count once. Imports do not populate plans, billing, watchlists, or live progress. Direct account sync requires a documented or approved provider integration that grants access to the intended data.

**File-free import.** Open Netflix or Prime Video history in the provider's own tab and copy the visible dated entries into StreamFolio. Pasted tab-separated rows can put the date first or last. Plain text can use a date heading followed by one title per line. Preview and confirm before saving. Labels and controls copied from the provider can appear in the preview, so select just the dates and titles. When a provider does not expose dated history, use manual entry. The app does not automate provider sign-in or access provider sessions.
