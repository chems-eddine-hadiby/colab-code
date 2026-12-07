# In'li Paris new-listing email monitor

Checks the public In'li Paris offers page every 30 minutes using GitHub Actions and emails only newly discovered listing URLs.

- Monitored page: https://www.inli.fr/locations/offres/paris-departement_d:75
- Alert recipient: `chemsseddine.hadiby@gmail.com`
- Runtime: GitHub-hosted runners; your computer can be off.

## 1. Configure email delivery

This project sends email through the Resend API (not Gmail SMTP).

1. Open this repository's **Settings → Secrets and variables → Actions**.
2. Add the repository secret **`RESEND_API_KEY`** with your Resend API key.
3. The destination address is configured in the workflows as `chemsseddine.hadiby@gmail.com`.
4. **`EMAIL_FROM` is optional.** If it is not set, the code uses Resend's test sender, `onboarding@resend.dev`.

Important: Resend's default test sender is intended for testing and restricts delivery to the email address associated with your Resend account. To send to other recipients later, verify a domain in Resend and use a sender address on that domain. Never commit API keys or other credentials.

Secrets are repository-specific: add `RESEND_API_KEY` to this repository; a secret in another repository is not automatically shared.

## 2. Test Resend without running the apartment monitor

Use this workflow whenever you want to check email delivery:

1. Open the repository's **Actions** tab.
2. Select **Resend email delivery test** in the left sidebar.
3. Click **Run workflow**, keep the branch as `main`, then click the green **Run workflow** button.
4. Open the run and inspect the **Send sample test email through Resend** step.
5. Check the inbox and spam folder for `chemsseddine.hadiby@gmail.com`.

The test sends one clearly labelled email with fictional sample apartment details (T2, sample rent, arrondissement and surface area). It does not fetch In'li, send a real-listing alert, or change `data/inli_seen.json`.

A green workflow run and a Resend email ID mean Resend accepted the request. Check your inbox/spam folder to confirm it arrived. If it fails, read the step's error message; do not share your API key in screenshots or logs.

## 3. Run the apartment monitor

Open **Actions → Inli Paris new-listing alerts → Run workflow** to start a manual check.

- The first successful run creates a baseline of current listing URLs and deliberately sends no email.
- Later runs notify only for listing URLs not present in the previous saved snapshot.
- No new listings means no email.

## 4. Schedule and saved history

- Scheduled runs use `7,37 * * * *` (every 30 minutes, UTC). GitHub may delay scheduled runs during busy periods.
- Listing history is stored in `data/inli_seen.json` and committed automatically.
- If In'li changes its page markup and no listing links can be found, the job fails rather than overwriting the saved history.
- The monitor currently detects newly discovered listing URLs. It does not yet alert when the rent, surface area, or other details change on an already-known URL.

## 5. Possible next improvements

1. **More reliable extraction:** prefer In'li's structured page data (such as JSON-LD or embedded application data) where available, then fall back to visible text. This should improve rent, arrondissement and surface-area accuracy.
2. **Data-quality checks:** flag missing or suspicious fields and show which details could not be extracted instead of silently guessing.
3. **Change alerts:** detect rent reductions/increases, updated surface area, and listing removals separately from brand-new apartments.
4. **Personal filters:** set a maximum monthly rent, preferred arrondissements, minimum surface area, or apartment types.
5. **Safer monitoring:** add retries for temporary network errors and a parser test using saved HTML fixtures.
6. **Delivery visibility:** record Resend message IDs and optionally monitor delivery/bounce events.

These are proposed enhancements, not features currently enabled.
