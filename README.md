# In'li Paris new-listing email monitor

Checks the public In'li Paris offers page every 30 minutes using GitHub Actions and emails only newly discovered listing URLs.

Target page: https://www.inli.fr/locations/offres/paris-departement_d:75

## One-time setup

1. Open the repository's **Settings → Secrets and variables → Actions**.
2. Select **New repository secret** and add:
   - `GMAIL_USERNAME`: your Gmail address (the account that sends the alerts).
   - `GMAIL_APP_PASSWORD`: a Google **App Password** for that account (not your normal Gmail password).
   - `ALERT_EMAIL`: the destination email address.
3. For Gmail, enable 2-Step Verification on the sending Google account, then create an App Password at https://myaccount.google.com/apppasswords. If Google does not offer App Passwords for the account, use another SMTP provider or a different notification method.
4. Open **Actions** in this repository. If prompted, enable GitHub Actions.
5. Select **Inli Paris new-listing alerts** and choose **Run workflow** to perform the first check.

The first successful run creates a baseline of currently listed apartments and deliberately sends no email. Later runs email only URLs not seen in that baseline. The history is stored in `data/inli_seen.json`.

## Notes

- Scheduled runs use GitHub-hosted runners; your computer does not need to be on.
- The schedule is `7,37 * * * *` (every 30 minutes, UTC), offset from the top of the hour to reduce peak-load delays. GitHub may delay scheduled runs during busy periods; this is not a guaranteed exact-time service.
- GitHub Actions scheduled workflows run from the repository's default branch. Keep this workflow on `main`.
- The scraper expects In'li listing detail links in the site's usual `/location-.../REFERENCE` URL format. If In'li changes its page markup, the job fails rather than overwriting the saved history. The first run deliberately sends no alert.
- Set `ALERT_EMAIL` to the destination inbox you want notified. The repository contains code and listing URLs only. Gmail credentials must be stored as GitHub Actions secrets and must never be committed to files.
