# Deploy ShantiVeer HMS to Vercel

This project is a Django application. Vercel can build and serve Django projects using its Python runtime. This guide uses the GitHub repository connected to Vercel so pushes to `main` create production deployments.

The optional local Ollama medical assistant has an additional network requirement: a Vercel function cannot reach Ollama at `127.0.0.1` on your workstation. See [MEDICAL_ASSISTANT_SETUP.md](MEDICAL_ASSISTANT_SETUP.md) before enabling that feature on Vercel. Do not expose Ollama directly to the public internet.

> **Production data warning:** Vercel Functions do not provide persistent local disk storage. Use a managed PostgreSQL/MySQL database and Cloudinary for uploaded files. Do not rely on SQLite or `/tmp` for production patient or billing data.

## 1. Prepare the required services

Before importing the repository, create:

1. A [Vercel account](https://vercel.com/signup) and a team/project that can access the GitHub repository.
2. A managed PostgreSQL database (recommended) or MySQL database that accepts connections from Vercel. Keep its connection URL and any required SSL settings private.
3. A [Cloudinary account](https://cloudinary.com/users/register_free) for persistent patient documents, doctor photos, and other uploads. Copy the Cloud Name, API Key, and API Secret from its dashboard.
4. An SMTP account if users need password reset emails. The project currently uses SMTP settings such as Hostinger's SMTP host.

## 2. Import the GitHub repository

1. In Vercel, choose **Add New → Project**.
2. Connect GitHub if asked, then import `kaifrana01/Shantiveer-Hospital-V1`.
3. Set **Root Directory** to the repository root (leave the default).
4. Let Vercel detect the Python/Django project. Do not select a Node.js framework preset.
5. Add the environment variables in the next section before the first production deployment.

The repository currently has a `vercel.json` built for Vercel's legacy Python builder. Current Vercel Django support can automatically detect Django and route requests. If Vercel reports a build/runtime configuration error, remove the legacy `builds`/`routes` override from `vercel.json` in a reviewed commit and redeploy; do not configure a static frontend build for this Django app.

## 3. Configure Vercel environment variables

Open **Project → Settings → Environment Variables**. Add each variable for **Production**, **Preview**, and **Development** as needed. Redeploy after changing variables.

| Variable | Required value |
|---|---|
| `DJANGO_SECRET_KEY` | A unique random value. Generate locally with `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`. Never reuse the example value. |
| `DJANGO_DEBUG` | `False` |
| `ALLOWED_HOSTS` | `your-project.vercel.app` and any custom hostname, comma-separated. The current settings also allow `.vercel.app`. |
| `CSRF_TRUSTED_ORIGINS` | Full origins including scheme, e.g. `https://your-project.vercel.app,https://www.example.com` |
| `DATABASE_URL` | Full managed database URL. PostgreSQL URLs are supported. For PostgreSQL, include the provider's SSL query/options when required. Leave `MYSQL_*` blank when using this option. |
| `CLOUDINARY_CLOUD_NAME` | Cloudinary cloud name |
| `CLOUDINARY_API_KEY` | Cloudinary API key |
| `CLOUDINARY_API_SECRET` | Cloudinary API secret |
| `EMAIL_HOST` | SMTP hostname, e.g. `smtp.hostinger.com` |
| `EMAIL_PORT` | Usually `587` for TLS |
| `EMAIL_USE_TLS` | `True` |
| `EMAIL_HOST_USER` | SMTP account username/address |
| `EMAIL_HOST_PASSWORD` | SMTP password or provider app password |
| `DEFAULT_FROM_EMAIL` | Sender address, e.g. `ShantiVeer Hospital <noreply@example.com>` |

Optional application settings include `HOSPITAL_NAME`, `HOSPITAL_ADDRESS`, `HOSPITAL_PHONE`, `HOSPITAL_UPI_ID`, `LOGIN_ATTEMPTS_LIMIT`, and `LOGIN_LOCKOUT_DURATION`. Set `ALLOW_DEMO_SETUP=False` in production. Never add `.env`, database passwords, SMTP passwords, or Cloudinary secrets to GitHub.

## 4. Deploy and initialize the database

1. Trigger the first deployment from the Vercel project page, or push to the configured production branch.
2. Wait for the build to finish and inspect the build/runtime logs for missing dependencies or environment variables.
3. Run Django migrations against the production database once, from a trusted local environment configured with the production `DATABASE_URL`:

   ```bash
   python -m pip install -r requirements.txt
   python manage.py migrate
   python manage.py createsuperuser
   ```

   Do not run demo seed commands against real patient or billing data. Repeat `migrate` after deploying each change that adds a migration. Back up the database before schema changes.

4. Open the deployment URL and confirm the login page, static CSS/images, database-backed pages, uploads, and SMTP password reset flow.
5. In **Settings → Domains**, add a custom domain if needed. Update DNS as Vercel instructs, then add its `https://` origin to `CSRF_TRUSTED_ORIGINS` and its hostname to `ALLOWED_HOSTS` if it is not already covered. Redeploy after environment changes.

## 5. Connect GitHub deployments

When the project is imported from GitHub, Vercel creates preview deployments for branches/PRs and production deployments for the configured production branch (normally `main`). To release an update:

```bash
git add <files>
git commit -m "Describe the change"
git push origin main
```

Monitor the build and deployment from the Vercel project's **Deployments** tab. Roll back by promoting a previously successful deployment there.

## 6. Important runtime limits and operations

- Vercel Functions have read-only application files and only temporary `/tmp` storage. Uploaded media must use Cloudinary (or another persistent object store); local uploads disappear.
- The current settings select a database cache when the `VERCEL` environment variable is present. The existing `build.sh` attempts `createcachetable` at build time, when an external database may not be reachable. If deployment logs show this step failing, do not make the build depend on the production database: configure a hosted cache, or change the Vercel cache setting to a supported shared cache before deployment.
- Long-running jobs, scheduled backups, and background workers are not run by an HTTP request automatically. Configure an external scheduler/worker and persistent backup storage for those tasks.
- Restrict database network access where possible, use TLS, rotate credentials if exposed, and enable automated database backups/retention with the database provider.

## Local run

On Windows PowerShell, from the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:DJANGO_SECRET_KEY = python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
$env:DJANGO_DEBUG = "True"
$env:DATABASE_URL = "sqlite:///local_dev.sqlite3"
python manage.py migrate
python manage.py runserver
```

Then browse to `http://127.0.0.1:8000/`. The SQLite database is for local development only. Use a database backup before switching or resetting local databases.
