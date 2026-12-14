# Giveaway Hunter — starter project

This is a starter implementation, not a finished production service or a signed APK.

## Included
- Native Android app (Kotlin + Jetpack Compose) with dashboard, contest list, and manual-action queue.
- FastAPI backend with SQLite storage and an hourly scheduler.
- Brave Search API integration for discovery (requires an API key).
- Deduplication by URL and a manual-review workflow.
- Safe-by-design entry handling: no CAPTCHA bypass, no fabricated identities, and no blanket form-bot. Automated entry adapters must be implemented per site and used only where contest rules permit.

## Architecture
Android app -> HTTPS API -> FastAPI service -> hourly scheduler -> search provider -> SQLite database.

The cloud backend must be hosted and running for hourly discovery and push notifications to work while the phone is off. This starter uses polling from Android; production push notifications should be added with Firebase Cloud Messaging (FCM).

## Backend setup
1. Install Python 3.11+.
2. `cd backend`
3. `python -m venv .venv`
4. Activate the virtual environment.
5. `pip install -r requirements.txt`
6. Set `BRAVE_SEARCH_API_KEY` in the environment.
7. Run `uvicorn app:app --host 0.0.0.0 --port 8000`

Example:
- macOS/Linux: `export BRAVE_SEARCH_API_KEY="your-key"`
- PowerShell: `$env:BRAVE_SEARCH_API_KEY="your-key"`

Set `SEARCH_INTERVAL_MINUTES=60` (default), `RESIDENCE_COUNTRY=Canada` (default), and optionally `DATABASE_PATH=./giveaways.db`. Discovery searches for Canada-eligible opportunities as well as international opportunities. Eligibility is not confirmed by search results and must be checked against official contest rules.

The Brave Search API is a dependency and may have usage limits or costs. Search results are leads, not proof that a contest is legitimate or open worldwide. The app should show eligibility as "unverified" until checked.

## Android setup
Open the `android` folder in Android Studio (current stable version), allow Gradle sync, then run on an Android device/emulator.

Before using a remote backend:
- Change `BASE_URL` in `android/app/src/main/java/com/example/giveawayhunter/data/Api.kt`.
- Use an HTTPS URL for a hosted backend. Android cleartext HTTP is disabled by default.
- Do not put API keys or personal entry details in the Android app.

## What remains before real-world use
- Deploy backend to a reliable cloud host and configure HTTPS.
- Add Firebase Cloud Messaging for reliable push alerts.
- Add account/profile setup with explicit consent and secure secrets storage.
- Add per-site entry adapters only after reviewing each site's rules and form requirements.
- Add eligibility checks, closing-date extraction, fraud/scam scoring, rate limits, audit logs, and privacy controls.
- Test each supported site end-to-end. Many contests are region-restricted, require social actions, or prohibit automated entries.

## Security
Do not commit API keys, passwords, email verification codes, or personal data. Use a secrets manager in production. This starter intentionally does not collect your home address or submit entries automatically.


## Stage 2: Android app workflow and manual-action alerts
- Added Home, Giveaways, Action Needed, and Settings tabs.
- Added refresh and Search Now actions.
- Added contest review flagging and task completion.
- Added WorkManager hourly polling for pending manual tasks and Android notifications.
- Android periodic work is best-effort; battery optimization and OS scheduling can delay it. For stronger alert delivery, configure Firebase Cloud Messaging in the deployed backend.
- Manual tasks are surfaced only when a contest is explicitly flagged for review in this starter. CAPTCHA/email/SMS detection requires site-specific integrations; it is not universal.


## Stage 3: strictly no-card discovery setup
This stage adds a GitHub Actions workflow and Mwmbl public search API integration.
- No payment card, paid hosting account, or search API key is required for this prototype.
- The workflow runs hourly (at minute 17) and rotates through seven prize categories. Each category is revisited about every seven hours.
- It stores only public contest listing metadata in `docs/results.json`; the feed is public when hosted with GitHub Pages.
- GitHub Actions standard runners are free for public repositories under GitHub's published policy. This is why the starter recommends a public repository. Do not put personal details, email addresses, home addresses, passwords, API keys, or entry records in it.
- Mwmbl documents an anonymous no-key API with a monthly request limit. This workflow makes about 720 requests per 30-day month, below the documented 1,000-request anonymous allowance, but provider limits and availability can change.
- Search results are leads only. The script does not claim contests are open to Canadians, does not submit entries, and does not bypass CAPTCHA or verification.

### GitHub setup (from a phone or computer)
1. Create a free GitHub account at https://github.com/signup and verify your email.
2. Create a **public** repository named `giveaway-hunter`. Public is required for the intended no-cost Actions runner and public Pages feed.
3. Upload the contents of this project ZIP to the repository, preserving folders (especially `.github/workflows`, `scripts`, and `docs`).
4. In the repository, open **Settings → Pages** and set **Deploy from a branch**, branch `main`, folder `/docs`, then Save.
5. Open **Actions** and enable workflows if GitHub asks. Open **Hourly giveaway discovery** and choose **Run workflow** once to test it.
6. The public feed should appear at `https://YOUR-GITHUB-USERNAME.github.io/giveaway-hunter/results.json` after Pages publishes.

The workflow uses the repository's built-in `GITHUB_TOKEN` and requires no API key or secret.

### Privacy warning
Because the repository and feed are public, anyone can see discovered giveaway links and metadata. Never upload personal entrant information to this repository. A future private account/profile and entry store must be handled separately from this public feed.

### Known limitations
- The free anonymous search allowance and provider uptime are not guaranteed service levels.
- The search integration currently rotates one category each hour; it is not a full-web crawler.
- The Android app still needs its feed URL wired to your new GitHub Pages URL.
- Push notifications and reliable manual-action detection are not yet fully integrated.
- Automated contest entry is intentionally not enabled; individual site rules and compliant entry adapters must be reviewed first.
