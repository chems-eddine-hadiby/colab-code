# In'li Paris new-listing email monitor

Checks the public In'li Paris offers page every 30 minutes using GitHub Actions and emails only newly discovered listing URLs.

Target page: https://www.inli.fr/locations/offres/paris-departement_d:75
Alert recipient: chemsseddine.hadiby@gmail.com

## Email delivery (same method as ANEF Tracker)

This monitor sends email through the **Resend API**, using the same `email_utils.py` approach as the `anef-tracker` repository. It does not use Gmail SMTP.

1. Open this repository's **Settings → Secrets and variables → Actions**.
2. Add the repository secret `RESEND_API_KEY` with the Resend API key already used by ANEF Tracker.
3. Add `EMAIL_FROM` with the same verified sender address used by ANEF Tracker. If omitted, the code falls back to Resend's `onboarding@resend.dev` test sender, which can only deliver to the email address verified in the Resend account.
4. The destination is configured as `chemsseddine.hadiby@gmail.com` in the workflow.

Secrets are repository-specific: add them to this repository as well; they are not automatically shared from ANEF Tracker. Never commit API keys or other credentials.

## Start the monitor

Open **Actions → Inli Paris new-listing alerts → Run workflow** once. The first successful run creates a baseline of current listings and deliberately sends no email. Later runs notify only for listing URLs that were not in the previous successful snapshot.

## Notes

- Scheduled runs use GitHub-hosted runners; your computer does not need to be on.
- The schedule is `7,37 * * * *` (every 30 minutes, UTC), offset from the top of the hour. GitHub may delay scheduled runs during busy periods.
- Listing history is stored in `data/inli_seen.json` and committed automatically.
- If In'li changes its page markup, the job fails rather than overwriting the saved history.
