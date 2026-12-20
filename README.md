# EduForex AI

Hackathon prototype by BytePair (Anupam Dev Burman and Vanshika). It takes an Indian student from a university fee invoice to being ready to pay: profile, invoice, cost, documents, plan, then a simulated payment. It never holds or sends money.

## Run it

Put your Groq key in `.env` first (copy `.env.example`). Then either:

**Docker** (includes Tesseract OCR)

```
docker compose up --build
```

**Without Docker**

```
pip install -r requirements.txt
npm --prefix frontend install
npm --prefix frontend run build
python -m uvicorn app.main:app --port 8000
```

Open http://localhost:8000. While changing the frontend, also run `npm --prefix frontend run dev` and open the address it prints.

Without a key, simple PDF invoices still work and the assistant gives saved answers. Photos then need Tesseract. To run Qwen locally through Ollama instead of Groq, see `.env.example`.

## Three-minute demo

1. **Landing:** press "Start Aarav's journey" (Aarav Sharma from Pune, a US$15,000 invoice due in 20 days).
2. **Invoice:** choose the "US tuition, $15,000" sample. Compare the fields with the invoice beside them and confirm.
3. **Cost:** three simulated quotes. Most of the extra cost is hidden in the exchange rate. Choose one.
4. **Documents:** press "Check all sample documents", then "Expired passport" to show a problem being caught. Press "Check all sample documents" again to fix it, and tick the bank details check by hand.
5. **Plan:** the summary and next steps update. Download the PDF report.
6. **Payment:** create the simulated payment, review it and send it to the partner bank. Then open the **Bank officer's desk**: choose "Ask for changes" to show the student being sent back, or approve it and play the two partner updates. Back in the student's view, "Try paying this invoice again" shows the duplicate being stopped.
7. **How we measure** (top right) lists each pilot metric as measured, by design, or still needing the pilot. Run `python scripts/make_proof.py` first to refresh the numbers.

## Use it from any MCP client (open source)

The same checked code is also available as an MCP server, built on the open Model Context Protocol and its MIT-licensed Python SDK. Any MCP client can use it, including ones that run a local open model through Ollama.

```
python -m app.mcp_server            # stdio, for desktop clients and the MCP Inspector
python -m app.mcp_server --http     # streamable HTTP at http://127.0.0.1:8765/mcp
```

Client configuration (stdio), with the path to this folder:

```json
{ "mcpServers": { "eduforex-ai": { "command": "python", "args": ["-m", "app.mcp_server"], "cwd": "D:/PLA/Hackathon" } } }
```

| Tool | What it does |
|---|---|
| `compare_forex_quotes` | All-in INR cost through three simulated providers, with GST, TCS and the LRS limit check |
| `document_checklist` | The documents a student usually needs, and which two RBI requires |
| `rules_and_facts` | Plain-words rules on LRS, TCS, GST, margin, documents and fraud, with no figures about a student |
| `list_sample_documents`, `check_sample_document` | Read a made-up sample PDF and show what is printed on it |

The in-app assistant uses the same server: every question goes through an MCP tool: costs use `compare_forex_quotes`, documents use `document_checklist`, and anything else uses `rules_and_facts`. The chat shows which tool answered. If a tool fails, the student is told. The tool is chosen by fixed rules and its arguments come from the student's plan, so the AI model never picks a tool or a figure.

The server is read-only and stateless: no database, no student records, and files are read only from `samples/`. There is deliberately no tool to approve or send a payment or to declare compliance. The client's model can ask questions, but every figure comes from this code.

## Who does what

| Module | AI (Qwen) does | Fixed code does |
|---|---|---|
| Document intelligence, `extract.py` | Copies printed text from the invoice | Reads amounts and dates, checks IBAN and SWIFT codes, highlights values not found in the document |
| Forex intelligence, `calc.py`, `assistant.py` | Explains the difference between quotes | All money maths, in exact decimals |
| Document checks, `documents.py` | Recognises the document and copies names, dates and the signature line | Compares them with the plan and decides pass, check or problem |
| Payment readiness, `plan.py` | Writes a short summary | Finds problems, builds the checklist and dates, decides "ready" |
| Payments, `payments.py` | Nothing | State machine, idempotency keys, duplicate detection. The partner bank's decision is simulated by a person |

The AI never sets a cost, a status or a payment step. Figures of 1,000 or more that it did not get from the plan are flagged. Questions are sent without names or account details, but reading an invoice sends the whole invoice to the AI service.

**Document checks use made-up documents only.** The server accepts only PDFs that contain the words "MADE-UP DEMO DOCUMENT", and checks this before anything is sent to the AI. Files are never saved; only the copied names, dates and similar details are kept. A pass means the details match, not that a document is genuine. Aarav's correct set, ready to upload by hand, is in `samples/aarav-correct` (the invoice first, then the other documents). Faulty ones for testing are in `samples/documents`.

**Duplicate protection.** Repeating a request with the same idempotency key returns the first payment. A new request for the same bill (account, invoice number, currency and amount) is refused, even if the file is uploaded again. A database unique index enforces this when requests arrive together.

## What is real and what is not

- **Real:** exchange rates (European Central Bank, through Frankfurter) and the tax rules below.
- **Made up:** the three providers, their margins and fees, the sample invoices and documents, and every payment.

Rules used, checked December 2026. Have a tax adviser confirm them before a pilot.

- TCS: 2% of the part above Rs 10 lakh per payer per year, nil for education loans.
- GST on conversion: slab method, CGST Rule 32(2)(b). Banks may choose a different method.
- LRS: US$250,000 per person per year, PAN mandatory. RBI's FAQ does not list education documents, so the app marks the others as "commonly requested".

## Before real users

Access is a random token kept in the browser, with no password or account recovery. Data in SQLite is not encrypted. Both need replacing before a pilot. PyMuPDF is licensed under AGPL, so check licensing before a closed-source release.

## Test and measure

```
python -m unittest                    # run from the project folder
python scripts/measure_accuracy.py    # field accuracy against the 90% pilot target
python scripts/make_samples.py        # refresh the samples when their due dates pass
```
