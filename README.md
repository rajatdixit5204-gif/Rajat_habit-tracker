# LifeSync – Streamlit Habit & Task Tracker

A pastel, spreadsheet-inspired monthly habit tracker with tasks, analytics, notes and optional Supabase cloud storage.

## 1. Run locally

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

Local demo login:
- Username: `rajat`
- Password: `ChangeMe123!`

**Change the demo password before publishing.** Local SQLite data is stored in `lifesync_local.db`.

## 2. Deploy on Streamlit Community Cloud

1. Create a GitHub repository, e.g. `LifeSync-Streamlit`.
2. Upload `app.py`, `requirements.txt`, `README.md`, and `supabase_schema.sql`.
3. Open https://share.streamlit.io/
4. Select the repository, branch `main`, and main file `app.py`.
5. Deploy.

## 3. Private login settings

In Streamlit Community Cloud:
1. Open your app → Settings → Secrets.
2. Add the following, replacing the sample values:

```toml
LOGIN_USERNAME = "your-username"
LOGIN_PASSWORD = "use-a-long-unique-password"
```

The app accepts `LOGIN_PASSWORD_SHA256` instead of `LOGIN_PASSWORD` if you prefer a SHA-256 hash. To generate one:

```bash
python -c "import hashlib; print(hashlib.sha256(b'YOUR_PASSWORD').hexdigest())"
```

Then add:

```toml
LOGIN_USERNAME = "your-username"
LOGIN_PASSWORD_SHA256 = "paste-generated-hash"
```

Do not upload passwords, `.streamlit/secrets.toml`, or `.env` files to GitHub.

## 4. Persistent cloud storage with Supabase (recommended)

The app uses SQLite automatically when Supabase is not configured. **On Streamlit Community Cloud, local files may be reset/replaced during app restarts or redeployments.** For reliable long-term data, connect Supabase.

1. Create a project at https://supabase.com/
2. Open SQL Editor and run the full contents of `supabase_schema.sql`.
3. In Supabase Project Settings → API, copy the Project URL and `service_role` key.
4. In Streamlit Cloud → App → Settings → Secrets, add:

```toml
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_KEY = "YOUR_SERVICE_ROLE_KEY"

LOGIN_USERNAME = "your-username"
LOGIN_PASSWORD_SHA256 = "your-password-sha256"
```

**Important:** The `service_role` key bypasses Supabase Row Level Security. It must only be stored in Streamlit Secrets, never in GitHub or client-side code. This app is designed as a single-user private app protected by its own login. Do not share the Streamlit app URL or secrets with others.

## 5. Features

- Monthly grid with week sections and one-click habit check-ins
- Add and remove habits
- Add tasks with due date, priority, repeat rule and reminder time
- One-click task completion
- Daily and habit-wise charts
- Monthly completion summary
- Dated notes and reminder list

## Reminder limitation

Reminder times are stored and shown in the app. This starter app does not send scheduled push notifications when the browser/app is closed. That requires a separate push notification service and additional configuration.

## Notes

- The app is intentionally single-user.
- Supabase schema is in `supabase_schema.sql`.
- If you change the database backend, retain the same columns and table names.
