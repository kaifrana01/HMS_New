# ShantiVeer AI Medical Assistant

The assistant is a Django template widget for the existing HMS. It is shown to Doctor and Admin users, retrieves only the selected patient's records, and calls a locally hosted Ollama model. The project does not contain a React frontend.

## Local setup (Windows PowerShell)

1. Install [Ollama](https://ollama.com/download/windows) on the same trusted computer or private server that will run Django.
2. Open PowerShell and download the configurable default chat and embedding models:

   ```powershell
   ollama pull qwen2.5:3b
   ollama pull nomic-embed-text
   ollama serve
   ```

   Keep `ollama serve` running. Ollama listens on port `11434` by default. Do not expose that port to the public internet.

3. In another PowerShell window, activate the project virtual environment, install the project requirements, and configure Django:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   $env:DJANGO_SECRET_KEY = "<a unique Django secret>"
   $env:DJANGO_DEBUG = "True"
   $env:DATABASE_URL = "sqlite:///local_dev.sqlite3"
   $env:OLLAMA_BASE_URL = "http://127.0.0.1:11434"
   $env:OLLAMA_MODEL = "qwen2.5:3b"
   $env:OLLAMA_EMBEDDING_MODEL = "nomic-embed-text"
   python manage.py migrate
   python manage.py runserver
   ```

   Create a secret using the command documented in `.env.example`, then paste its output as the value. Use your normal managed database instead of SQLite when running a shared/staging HMS.

4. Sign in using a Doctor or Admin account and open any dashboard page. Click the floating AI icon, enter a patient UHID, select the patient, then ask a question. The account must belong to the Django `Doctor` or `Admin` group (or be a superuser).

5. If changing models, set `OLLAMA_MODEL` and `OLLAMA_EMBEDDING_MODEL` to models already pulled on the Ollama host. Restart Django after changing environment variables.

For Vercel, `MEDICAL_ASSISTANT_ENABLED` defaults to `False`. Leave it disabled unless a private, approved connection to Ollama is configured. If configured, explicitly set `MEDICAL_ASSISTANT_ENABLED=True` and `OLLAMA_BASE_URL` in the Vercel project environment.

## What the assistant can retrieve

- Patient demographics and profile fields that exist in the current schema.
- Recent OPD visits and their existing prescription diagnosis, medicine text, and advice.
- Recent IPD admission diagnoses and admission details.
- Recent lab investigation result values, units, reference ranges, and report identifiers.

The current patient model has no allergy field, so the assistant explicitly reports allergy information as unavailable. Clinical results are presented as recorded; do not treat generated interpretations as verified abnormality flags. Confirm values and reference ranges in the original report.

LangChain splits the selected patient's records into chunks, Ollama creates local embeddings, and Chroma retrieves relevant chunks with a patient ID filter. A new in-memory Chroma collection is used per request and is not persisted to disk. Chat history is kept in the browser page memory per patient and sent only to the configured Ollama endpoint. Audit rows store the user, patient reference, timestamp, outcome, and SHA-256 digest of the question; they do not store the question or generated answer.

## Access and safety notes

- Context and chat endpoints require authentication and explicitly allow only Doctor and Admin group members or superusers.
- No patient identifier means no patient-specific answer. The server fetches context from the HMS database for each request; the browser cannot submit arbitrary context records.
- The system prompt frames output as clinician decision support, prohibits autonomous diagnosis and medication/dose instructions, asks the model not to invent missing information, and requests source labels.
- A language model can still be wrong. Verify every statement and make all diagnosis, investigation, and treatment decisions clinically.
- The Ollama server receives the selected patient context and question. Restrict network access to that host and apply your organization's patient-data policies.

## Vercel

The normal Vercel Django deployment cannot reach Ollama at `127.0.0.1` on a developer's computer: that address refers to the Vercel function itself. Do not expose an Ollama port publicly to make the feature work. To use the assistant with Vercel, the Django function and Ollama must communicate through an approved private network, with Ollama reachable at a private `OLLAMA_BASE_URL`; review data protection, authentication, TLS, provider egress, function limits, and operational availability first. Otherwise, deploy the HMS and Ollama together on trusted private infrastructure. The assistant is disabled gracefully with a service-unavailable message when the local Ollama service or model dependencies are unavailable.
