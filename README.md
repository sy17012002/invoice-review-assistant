# Invoice Review Assistant

Upload a text-based PDF invoice and see its invoice number, issue date, subtotal, tax, and printed total. The backend uses exact decimal arithmetic to flag a total that differs from subtotal plus tax. Missing, invalid, and ambiguous fields are flagged for review.

The arithmetic check covers simple, single-currency invoices with an explicit tax amount and a dot decimal separator. Invoices with discounts, shipping, withholding, or other adjustments may need manual review. A pass means the extracted fields were present and the tested amounts match.

## Agentic review workflow

LangGraph orchestrates extraction, deterministic Decimal validation, and conditional routing:

```mermaid
flowchart TD
    A[PDF extraction request] --> B[Extract facts]
    B -->|Transient provider error; max 2 attempts| B
    B --> C[Validate fields and amounts]
    C -->|No issue| D[Checks passed]
    C -->|Missing, ambiguous or inconsistent| E[Manual review required]
    E --> F[Reviewer transcribes printed fields]
    F --> C
```

The existing multipart POST /api/invoices/review response now includes a workflow trace, number of extraction attempts, and disposition. POST /api/invoices/revalidate accepts reviewer-transcribed values, reruns the graph's validation route without calling Gemini, and labels the result as manual. Passing the arithmetic checks is not payment authorization or proof that manually entered values match the original PDF. No invoice data is persisted by this demo: manual revalidation is a new request, not durable LangGraph interrupt/checkpoint resume. Persistent review queues would need authenticated users, per-invoice access control, encrypted storage and a durable checkpointer.

## Run locally on Windows

Use Python 3.11 or later and Node.js 22.12 or later. From the extracted project directory, run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd install
npm.cmd run build
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000
```

Open the [app on port 8000](http://127.0.0.1:8000) or the [FastAPI docs](http://127.0.0.1:8000/docs). Select **Valid invoice**, **Wrong total**, or **Missing number**, then choose **Review invoice**. The valid sample passes. The wrong-total sample shows a difference of 100.00. The missing-number sample needs review even though its amounts match.

For frontend development, run `npm.cmd run dev` in another terminal while the API is running on port 8000. On macOS/Linux use `.venv/bin/python` and `npm` in place of the Windows commands.

## Enable Gemini

The app starts in local mode, which extracts explicitly labeled values from the PDF text. For Gemini mode, set `INVOICE_MODE=gemini` and provide `GEMINI_API_KEY` through the server environment. Set `GEMINI_MODEL` if you need a different model from the default, `gemini-3.5-flash-lite`. Start or restart Uvicorn after setting the variables.

Gemini mode sends selectable text from the invoice to the provider. Use the synthetic files for demos. PDF bytes and invoice details are not persisted by the app.

## Test

```powershell
python -m unittest discover -s tests -p test_review.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The first command checks extraction and amount validation with plain text and uses the Python standard library only. The second also uploads the synthetic PDFs to the FastAPI test client. Recreate the included fixtures with `python tests/make_samples.py`.

## Run with Docker

```bash
docker build -t invoice-review-assistant .
docker run --rm -p 8080:8080 invoice-review-assistant
```

Open [the app on port 8080](http://localhost:8080). The Dockerfile uses Node to build React and Python to serve the result and run FastAPI.

## Deploy to Google Cloud Run

Use a billing-enabled Google Cloud project and an authenticated Google Cloud CLI or Cloud Shell. Set `PROJECT_ID` to your project ID and run these commands from the repository root:

```bash
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --project="$PROJECT_ID"
gcloud run deploy invoice-review-assistant \
  --source . \
  --project "$PROJECT_ID" \
  --region asia-south1 \
  --port 8080 \
  --set-env-vars INVOICE_MODE=local \
  --no-allow-unauthenticated \
  --max-instances 1
```

Cloud Build uses the Dockerfile to build the image. For build service account requirements, see [Google Cloud's source deployment guide](https://cloud.google.com/run/docs/configuring/services/build-service-account).

To open the private deployment, run:

```bash
gcloud run services proxy invoice-review-assistant --project "$PROJECT_ID" --region asia-south1 --port 8080
```

Open [localhost:8080](http://localhost:8080), or use **Web Preview → Preview on port 8080** in Cloud Shell. The deployed service was tested with three synthetic PDFs. The valid invoice passed, the wrong total showed a difference of 100.00, and the missing invoice number was flagged for review.
