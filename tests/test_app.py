import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal as D
from pathlib import Path
from unittest.mock import patch

import httpx
import pymupdf
from fastapi.testclient import TestClient

from app import assistant, calc, documents, extract, llm, plan, rates
from app.main import ROOT, app
from app.parsing import iban_ok, parse_amount, parse_currency, parse_date, swift_ok

import asyncio

from mcp import Client

from app.mcp_server import mcp as eduforex_mcp

FX = {"inr": {"USD": D("90"), "GBP": D("120"), "EUR": D("100")}, "date": "2026-12-15", "live": True}
NOW = date(2026, 12, 16)
PROFILE = {"name": "Aarav Sharma", "destination": "US", "university": "Example University", "fee_currency": "USD",
           "expected_fee": "15000"}
DETAILS = {"amount": "15000", "currency": "USD", "due_date": "2027-01-29", "invoice_number": "INV-2027-001",
           "university_name": "Example University", "student_name": "Aarav Sharma", "beneficiary_name": "Uni",
           "swift_bic": "EXMPUS33", "account_number": "000987654321", "payment_reference": "r"}
EVERY = ["beneficiary", "pan", "a2", "invoice", "offer", "passport", "funds", "relation"]


def build(ready=EVERY, provider="Demo Bank A", **changes):
    return plan.build(plan.Profile(**PROFILE), plan.InvoiceDetails(**{**DETAILS, **changes}),
                      plan.Settings(provider=provider), list(ready), NOW)


class Parsing(unittest.TestCase):
    def test_amounts(self):
        for raw, want in {"GBP 19,500.00": "19500.00", "EUR 11.904,00": "11904.00", "12 500,50": "12500.50",
                          "$1,234,567.89": "1234567.89", "12,500": "12500", "950.5": "950.5",
                          "CHF 1'200.00": "1200.00"}.items():
            self.assertEqual(parse_amount(raw), (D(want), None), raw)
        self.assertEqual(parse_amount("12.500")[0], D("12500"))
        self.assertIsNotNone(parse_amount("12.500")[1])
        self.assertIsNone(parse_amount("nil")[0])

    def test_dates(self):
        for raw in ("2027-01-25", "25 January 2027", "January 25, 2027", "25th Jan 2027", "25/01/2027", "01/25/2027",
                    "25.01.2027", "Monday, 25 January 2027"):
            self.assertEqual(parse_date(raw), (date(2027, 1, 25), None), raw)
        self.assertIsNone(parse_date("03/04/2027")[0])  # ambiguous, so ask
        self.assertEqual(parse_date("03.04.2027")[0], date(2027, 4, 3))
        self.assertIsNone(parse_date("31/02/2027")[0])

    def test_currency_is_never_guessed_from_a_bare_dollar(self):
        self.assertIsNone(parse_currency("$", "$500"))
        self.assertEqual(parse_currency("$", "CAD 500"), "CAD")
        self.assertEqual(parse_currency("A$"), "AUD")

    def test_bank_codes(self):
        self.assertTrue(iban_ok("GB82 WEST 1234 5698 7654 32"))
        self.assertFalse(iban_ok("GB82 WEST 1234 5698 7654 33"))
        self.assertTrue(swift_ok("EXMPGB2L"))
        self.assertFalse(swift_ok("EXMPGB2"))


class Money(unittest.TestCase):
    def test_conversion_gst_slabs(self):
        for inr, want in {10000: "45.00", 100000: "180.00", 500000: "540.00", 1000000: "990.00", 1500000: "1080.00",
                          100000000: "10800.00"}.items():
            self.assertEqual(calc.conversion_gst(D(inr)), D(want), inr)

    def test_tcs_only_on_the_part_above_ten_lakh(self):
        for amount, sent, want in ((1000000, 0, 0), (1200000, 0, 4000), (300000, 900000, 4000), (300000, 1500000, 6000)):
            self.assertEqual(calc.education_tcs(D(amount), D(sent), False), D(want))
        self.assertEqual(calc.education_tcs(D(5000000), D(0), True), 0)

    def test_quote_by_hand(self):
        # GBP 10,000 at 120 plus 1% = 12,12,000. Fee 500 + 90 GST.
        # Conversion GST = 18% of (5500 + 212). TCS = 2% of 2,12,000.
        q = calc.quote(D(10000), D(120), calc.Provider("x", D("0.01"), D(500), ""), D(0), False)
        self.assertEqual((q["converted"], q["margin_cost"], q["gst"], q["tcs"]),
                         (D(1212000), D(12000), D("1118.16"), D(4240)))
        self.assertEqual(q["cost"], D("1213618.16"))
        self.assertEqual(q["cash_needed"], D("1217858.16"))


@patch.object(rates, "get_rates", lambda: FX)
class Planning(unittest.TestCase):
    def test_never_ready_with_a_problem_or_pending_step(self):
        self.assertEqual(build()["status"], "ready")
        self.assertEqual(build(provider="")["status"], "pending")
        for item in EVERY:
            self.assertEqual(build([e for e in EVERY if e != item])["status"], "pending", item)
        for bad in ({"iban": "GB82WEST12345698765433"}, {"swift_bic": ""}, {"account_number": ""},
                    {"due_date": "2026-12-01"}, {"amount": "300000"}, {"beneficiary_name": " "}):
            self.assertEqual(build(**bad)["status"], "fix", bad)

    def test_mismatch_with_profile_is_flagged_without_repeating_names(self):
        self.assertEqual(build()["issues"], [])
        for change in ({"student_name": "Someone Else"}, {"university_name": "Other College"}, {"currency": "GBP"},
                       {"amount": "20000"}, {"swift_bic": "EXMPNGLA"}):
            issues = build(**change)["issues"]
            self.assertEqual([i["level"] for i in issues], ["check"], change)
            self.assertNotIn("Someone", issues[0]["text"])

    def test_timeline_counts_working_days(self):
        self.assertEqual([r["date"] for r in build()["timeline"]], [date(2027, 1, d) for d in (15, 20, 22, 28, 29)])
        self.assertTrue(build(due_date="2026-12-18")["timeline"][0]["late"])


class Api(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for p in (patch.dict(os.environ, {"DB_PATH": str(Path(folder.name) / "t.db")}),
                  patch.object(rates, "get_rates", lambda: FX), patch.object(llm, "available", lambda: False)):
            p.start()
            self.addCleanup(p.stop)
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.login()

    def login(self):
        self.client.headers.pop("Authorization", None)
        r = self.client.post("/api/students", json=PROFILE)
        self.client.headers["Authorization"] = "Bearer " + r.json()["token"]

    def call(self, method, path, want=200, **kw):
        r = self.client.request(method, "/api" + path, **kw)
        self.assertEqual(r.status_code, want, r.text)
        return r

    def prepare(self, ready=EVERY):
        """Profile -> upload -> extract -> confirm -> choose provider -> documents."""
        pdf = (ROOT / "samples/us-tuition.pdf").read_bytes()
        n = self.call("POST", "/invoices/upload", 201, files={"file": ("i.pdf", pdf)}).json()["invoice"]["id"]
        fields = self.call("POST", f"/invoices/{n}/extract").json()["invoice"]["extraction"]["fields"]
        self.assertEqual(fields["amount_due"]["value"], "15000.00")
        due = str(plan.today() + timedelta(days=30))
        self.call("PUT", f"/invoices/{n}", json={**DETAILS, "due_date": due})
        self.call("POST", "/forex/compare", json={"invoice_id": n, "provider": "Demo Forex Partner C"})
        j = self.call("POST", "/documents/check", json={"invoice_id": n, "ready": ready}).json()
        return n, j

    def pay(self, n, key="key-12345", want=201):
        return self.call("POST", "/payments/simulate", want, json={"invoice_id": n}, headers={"Idempotency-Key": key}).json()

    def test_whole_journey(self):
        n, j = self.prepare()
        self.assertEqual(j["plan"]["status"], "ready")
        self.assertIn("complete", self.call("POST", "/payment-plan/generate", json={"invoice_id": n}).json()["invoice"]["summary"]["text"])
        self.assertIn("BEGIN:VEVENT", self.call("GET", f"/payment-plan/{n}/calendar").text)
        with pymupdf.open(stream=self.call("GET", f"/payment-plan/{n}/report").content, filetype="pdf") as doc:
            self.assertIn("INV-2027-001", "".join(p.get_text() for p in doc))
        pid = self.pay(n)["journey"]["payment"]["id"]
        self.call("POST", f"/payments/{pid}/advance", 409, json={"to": "completed"})  # no skipping
        self.call("POST", f"/payments/{pid}/advance", 409, json={"to": "processing"})  # the bank must decide first
        for to in ("ready_for_review", "submitted", "approved", "processing", "completed"):
            self.call("POST", f"/payments/{pid}/advance", json={"to": to})
        done = self.call("GET", f"/payments/{pid}").json()
        self.assertEqual([e["status"] for e in done["events"]],
                         ["draft", "ready_for_review", "submitted", "approved", "processing", "completed"])
        self.call("POST", f"/payments/{pid}/advance", 409, json={"to": "cancelled"})

    def test_bank_can_ask_for_changes_or_reject(self):
        n, _ = self.prepare()
        pid = self.pay(n)["journey"]["payment"]["id"]
        for to in ("ready_for_review", "submitted"):
            self.call("POST", f"/payments/{pid}/advance", json={"to": to})
        j = self.call("POST", f"/payments/{pid}/advance", json={"to": "changes_requested", "note": "Proof of funds needed"}).json()
        self.assertEqual(j["payment"]["events"][-1]["note"], "Proof of funds needed")
        self.call("PUT", f"/invoices/{n}", 409, json=DETAILS)  # still locked until it is cancelled
        self.call("POST", f"/payments/{pid}/advance", json={"to": "cancelled"})
        self.call("PUT", f"/invoices/{n}", json=DETAILS)
        self.call("POST", "/documents/check", json={"invoice_id": n, "ready": EVERY})  # editing resets bank verification
        pid = self.pay(n, "second-key-1")["journey"]["payment"]["id"]
        for to in ("ready_for_review", "submitted", "rejected"):
            j = self.call("POST", f"/payments/{pid}/advance", json={"to": to}).json()
        self.assertIsNone(j["payment"])  # a rejected payment no longer locks the invoice
        self.call("PUT", f"/invoices/{n}", json=DETAILS)
        self.call("POST", "/documents/check", json={"invoice_id": n, "ready": EVERY})
        self.pay(n, "third-key-12")  # the student can try again
        self.call("POST", f"/payments/{pid}/advance", 409, json={"to": "approved"})

    def test_unready_payment_is_refused(self):
        n, _ = self.prepare(ready=["pan"])
        self.assertIn("not ready", self.pay(n, want=409)["detail"])

    def test_same_key_replays_and_new_key_is_a_duplicate(self):
        n, _ = self.prepare()
        first = self.pay(n)["journey"]["payment"]["reference"]
        again = self.pay(n, want=200)
        self.assertEqual((again["created"], again["journey"]["payment"]["reference"]), (False, first))
        self.assertIn(first, self.pay(n, "another-key", 409)["detail"])
        n2, _ = self.prepare()  # the same invoice uploaded again
        self.assertIn(first, self.pay(n2, "third-key-1", 409)["detail"])
        self.pay(n2, want=422)  # the first key reused for a different invoice row

    def test_simultaneous_submissions_create_one_payment(self):
        n, _ = self.prepare()
        def send(i):
            return self.client.post("/api/payments/simulate", json={"invoice_id": n}, headers={"Idempotency-Key": f"race-key-{i}"}).status_code
        with ThreadPoolExecutor(8) as pool:
            codes = list(pool.map(send, range(16)))
        self.assertEqual((codes.count(201), codes.count(409)), (1, 15))

    def test_plan_locks_until_the_payment_is_cancelled(self):
        n, _ = self.prepare()
        pid = self.pay(n)["journey"]["payment"]["id"]
        self.call("PUT", f"/invoices/{n}", 409, json=DETAILS)
        self.call("POST", f"/payments/{pid}/advance", json={"to": "cancelled"})
        self.call("PUT", f"/invoices/{n}", json=DETAILS)

    def test_editing_details_resets_bank_verification(self):
        n, _ = self.prepare()
        j = self.call("PUT", f"/invoices/{n}", json={**DETAILS, "account_number": "999"}).json()
        self.assertIn("Receiving bank details verified", j["plan"]["missing"])

    def test_students_cannot_see_each_other(self):
        n, _ = self.prepare()
        pid = self.pay(n)["journey"]["payment"]["id"]
        self.login()
        self.call("GET", f"/payments/{pid}", 404)
        self.call("GET", f"/payment-plan/{n}/report", 404)
        self.call("PUT", f"/invoices/{n}", 404, json=DETAILS)
        self.client.headers["Authorization"] = "Bearer wrong"
        self.call("GET", "/students/me", 401)

    def add(self, n, name, want=200):
        path = ROOT / "samples/documents" / f"{name}.pdf"
        return self.call("POST", "/documents/upload", want, data={"invoice_id": n}, files={"file": (path.name, path.read_bytes())}).json()

    def items(self, j):
        return {d["id"]: d for d in j["plan"]["checklist"]}

    def test_uploads_pass_without_ticking(self):
        n, _ = self.prepare(ready=["beneficiary", "invoice"])
        for name in ("passport", "pan-card", "form-a2", "offer-letter", "bank-statement", "relationship"):
            j = self.add(n, name)
        self.assertEqual([i for i, d in self.items(j).items() if d["check"] and d["check"]["status"] != "passed"], [])
        self.assertEqual(j["plan"]["status"], "ready")
        self.pay(n)
        self.add(n, "passport", 409)  # locked by the payment

    def test_aarav_correct_folder_uploads_pass(self):
        n, _ = self.prepare(ready=["beneficiary", "invoice"])
        folder = ROOT / "samples/aarav-correct"
        for path in sorted(folder.glob("[1-6]-*.pdf")):
            j = self.call("POST", "/documents/upload", data={"invoice_id": n}, files={"file": (path.name, path.read_bytes())}).json()
        self.assertEqual([i for i, d in self.items(j).items() if d["check"] and d["check"]["status"] != "passed"], [])
        self.assertEqual(j["plan"]["status"], "ready")

    def test_bad_documents_block_even_when_ticked(self):
        n, _ = self.prepare()
        for name, item in (("passport-expired", "passport"), ("form-a2-unsigned", "a2"), ("offer-letter-other-student", "offer")):
            self.assertEqual(self.items(self.add(n, name))[item]["check"]["status"], "fix", name)
            j = self.call("POST", "/documents/check", json={"invoice_id": n, "ready": EVERY}).json()
            self.assertEqual((self.items(j)[item]["ready"], j["plan"]["status"]), (False, "pending"), name)
            self.pay(n, want=409)
            self.assertNotIn("Kabir", json.dumps(j["plan"]["next_steps"]))
            j = self.call("DELETE", f"/documents/{n}/{item}").json()
            self.assertEqual(j["plan"]["status"], "ready")  # removing the file returns to the tick

    def test_ask_endpoint_reports_the_mcp_tool_used(self):
        n, _ = self.prepare()
        with patch.object(llm, "chat", side_effect=llm.LLMError("off")):
            r = self.call("POST", "/ask", json={"question": "Which provider is cheapest?"}).json()
            plain = self.call("POST", "/ask", json={"question": "What should I do next?"}).json()
        self.assertEqual([t["tool"] for t in r["tools"]], ["compare_forex_quotes"])
        self.assertEqual([x["tool"] for x in plain["tools"]], ["rules_and_facts"])

    def test_results_follow_changes_to_the_payer(self):
        n, _ = self.prepare()
        self.assertEqual(self.items(self.add(n, "pan-card"))["pan"]["check"]["status"], "passed")
        j = self.call("POST", "/documents/check", json={"invoice_id": n, "payer": "student", "ready": []}).json()
        self.assertEqual(self.items(j)["pan"]["check"]["status"], "check")

    def test_unneeded_documents_and_other_students(self):
        n, _ = self.prepare()
        self.assertIn("does not need", self.add(n, "loan-letter", 422)["detail"])
        self.login()
        self.add(n, "passport", 404)
        self.call("DELETE", f"/documents/{n}/passport", 404)

    def test_bad_input(self):
        n = self.call("POST", "/invoices/upload", 201, files={"file": ("x.pdf", b"hello")}).json()["invoice"]["id"]
        self.call("POST", f"/invoices/{n}/extract", 422)
        self.call("PUT", f"/invoices/{n}", 422, json={**DETAILS, "amount": "-1"})
        self.call("POST", "/forex/compare", 409, json={"invoice_id": n})

    def test_delete_removes_everything(self):
        self.pay(self.prepare()[0])
        self.call("DELETE", "/students/me", 204)
        self.call("GET", "/students/me", 401)


def reply(content, status=200):
    body = {"choices": [{"message": {"content": content}}]}
    return patch.object(httpx, "post", return_value=httpx.Response(status, json=body))


class WithAI(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"GROQ_API_KEY": "test", "LLM_BASE_URL": "", "LLM_MODEL": ""})
        env.start()
        self.addCleanup(env.stop)
        self.pdf = (ROOT / "samples/uk-tuition.pdf").read_bytes()

    def test_invented_value_is_flagged(self):
        raw = {"student_name": "Rohan Mehta", "swift_bic": "FAKEGB2L", "amount_due": "GBP 19,500.00"}
        with reply(json.dumps(raw)) as post:
            f = extract.extract(self.pdf)["fields"]
        self.assertEqual([f[k]["status"] for k in ("student_name", "swift_bic", "iban")], ["found", "check", "missing"])
        self.assertEqual((f["amount_due"]["value"], f["currency"]["value"]), ("19500.00", "GBP"))
        self.assertEqual(post.call_args.kwargs["json"]["reasoning_format"], "hidden")

    def test_rejected_key_is_reported_once_and_then_skipped(self):
        try:
            with reply("", 401) as post:
                with self.assertRaises(llm.LLMError):
                    llm.chat([{"role": "user", "content": "x"}])
            self.assertEqual(post.call_count, 1)  # the backup model is not tried with the same key
            self.assertIn("rejected", llm.problem())
            with reply("hi") as post, self.assertRaises(llm.LLMError):
                llm.chat([{"role": "user", "content": "x"}])
            post.assert_not_called()  # skipped, so screens stay fast
        finally:
            llm._hold(0)

    def test_unmarked_documents_never_reach_the_ai(self):
        for file in (self.pdf, (ROOT / "samples/australia-photo.png").read_bytes()):
            with reply("{}") as post, self.assertRaises(documents.DocumentError):
                documents.read(file)
            post.assert_not_called()

    def test_document_facts_must_be_printed(self):
        file = (ROOT / "samples/documents/passport-expired.pdf").read_bytes()
        with reply(json.dumps({"type": "passport", "person_name": "Aarav Sharma", "expiry_date": "01 January 2040"})):
            kind, facts = documents.read(file)
        self.assertEqual((kind, facts["person_name"], facts["expiry_date"]), ("passport", "Aarav Sharma", ""))
        result = documents.review("passport", {"passport": facts}, plan.Profile(**PROFILE), "family", NOW)
        self.assertEqual(result["status"], "check")
        with reply('{"type": "other"}'), self.assertRaises(documents.DocumentError):
            documents.read(file)

    def test_photo_uses_vision_and_needs_checking(self):
        with reply('{"student_name": "Meera Iyer"}') as post:
            f = extract.extract((ROOT / "samples/australia-photo.png").read_bytes())["fields"]
        self.assertEqual(f["student_name"]["status"], "check")
        self.assertIn("image_url", json.dumps(post.call_args.kwargs["json"]))

    def test_photo_falls_back_to_ocr(self):
        with reply("", 429), patch.object(extract, "ocr", lambda _: "Amount Due: AUD 16,800.00"):
            r = extract.extract((ROOT / "samples/australia-photo.png").read_bytes())
        self.assertEqual((r["fields"]["amount_due"]["value"], r["fields"]["amount_due"]["status"]), ("16800.00", "check"))

    def test_tries_the_backup_model_then_labels(self):
        with reply("", 404) as post:
            r = extract.extract(self.pdf)
        self.assertEqual([c.kwargs["json"]["model"] for c in post.call_args_list],
                         ["qwen/qwen3.8-27b", "openai/gpt-oss-120b"])
        self.assertEqual((r["engine"], r["fields"]["amount_due"]["value"]), ("labels", "19500.00"))

    def test_ollama_needs_no_key_and_never_receives_one(self):
        with patch.dict(os.environ, {"LLM_BASE_URL": "http://localhost:11434/v1", "LLM_MODEL": "qwen-local"}), reply("hi") as post:
            llm.chat([{"role": "user", "content": "x"}])
        self.assertEqual(post.call_args.args[0], "http://localhost:11434/v1/chat/completions")
        self.assertEqual(post.call_args.kwargs["headers"], {})
        self.assertNotIn("reasoning_format", post.call_args.kwargs["json"])

    def test_answers_flag_new_figures_and_hide_names(self):
        with patch.object(rates, "get_rates", lambda: FX):
            p = build(student_name="Secret Name")
        with patch.object(rates, "get_rates", lambda: FX), reply("TCS starts above ₹10 lakh. You could save ₹45,678.") as post:
            r = assistant.ask("Explain TCS", [], p, "English")
            summary = assistant.summarise(p, "English")
        self.assertEqual(r["unverified"], [45678])
        self.assertFalse(summary["ai"])  # the rule-based text replaced it
        sent = json.dumps(post.call_args.kwargs["json"])
        for secret in ("Secret Name", "000987654321", "EXMPUS33"):
            self.assertNotIn(secret, sent)

    def test_assistant_gets_figures_through_mcp_not_from_the_model(self):
        with patch.object(rates, "get_rates", lambda: FX):
            p = build()
            with patch.object(llm, "chat", side_effect=llm.LLMError("off")):
                r = assistant.ask("Which provider is cheapest?", [], p, "English", {"already_sent_inr": "0", "payer": "family"})
                none = assistant.ask("What should I do next?", [], p, "English")
        self.assertEqual([t["tool"] for t in r["tools"]], ["compare_forex_quotes"])
        self.assertIn(p["quotes"][0]["provider"], r["answer"])
        self.assertIn("simulated", r["answer"])
        self.assertEqual([x["tool"] for x in none["tools"]], ["rules_and_facts"])
        self.assertIn("Your next step", none["answer"])  # a plan question, so the saved answer uses the plan

    def test_ai_is_given_the_tool_result_and_no_names(self):
        with patch.object(rates, "get_rates", lambda: FX):
            p = build(student_name="Secret Name")
            with reply("The cheapest is shown below.") as post:
                r = assistant.ask("Which provider is cheapest?", [], p, "English", {})
        sent = json.dumps(post.call_args.kwargs["json"])
        self.assertIn("TOOL RESULT", sent)
        self.assertNotIn("Secret Name", sent)
        self.assertEqual(r["tools"][0]["tool"], "compare_forex_quotes")

class McpServer(unittest.TestCase):
    def call(self, tool, args):
        async def go():
            async with Client(eduforex_mcp) as c:
                return await c.call_tool(tool, args)
        return asyncio.run(go())

    def test_only_safe_tools_are_offered(self):
        async def go():
            async with Client(eduforex_mcp) as c:
                return sorted(t.name for t in (await c.list_tools()).tools)
        self.assertEqual(asyncio.run(go()), ["check_sample_document", "compare_forex_quotes", "document_checklist", "list_sample_documents", "rules_and_facts"])

    def test_quotes_match_the_web_app_maths(self):
        with patch("app.rates.get_rates", return_value={"inr": {"USD": D("90"), **{c: D("90") for c in ("GBP", "EUR")}}, "date": "2026-01-01", "live": False}):
            r = self.call("compare_forex_quotes", {"amount": "15000", "currency": "USD"})
        out = json.loads(r.content[0].text)
        self.assertFalse(r.is_error)
        expected = calc.all_quotes(D("15000"), D("90"), D(0), False)[0]
        self.assertEqual((out["cheapest"], D(out["quotes"][0]["cash_needed"])), (expected["provider"], expected["cash_needed"]))
        self.assertIn("Simulated", out["notice"])

    def test_checklist_and_file_limits(self):
        ids = [d["id"] for d in json.loads(self.call("document_checklist", {"payer": "family", "funding": "loan"}).content[0].text)["documents"]]
        self.assertIn("loan", ids)
        self.assertNotIn("funds", ids)
        for bad in ("../.env", "../README.md", "C:/Windows/win.ini"):
            self.assertTrue(self.call("check_sample_document", {"name": bad}).is_error, bad)

    def test_reads_a_made_up_sample_and_never_judges_it(self):
        with patch("app.llm.chat_json", side_effect=llm.LLMError("off")):
            out = json.loads(self.call("check_sample_document", {"name": "aarav-correct/1-passport.pdf"}).content[0].text)
        self.assertEqual(out["item"], "passport")
        self.assertNotIn("compliant", json.dumps(out).replace("cannot approve a payment or declare compliance", ""))


class EveryQuestionUsesATool(unittest.TestCase):
    def test_routing_and_failure_are_visible(self):
        from app import mcp_tools
        self.assertEqual(mcp_tools.pick("Which provider is cheapest?"), "compare_forex_quotes")
        self.assertEqual(mcp_tools.pick("What documents do I need?"), "document_checklist")
        self.assertEqual(mcp_tools.pick("Is this invoice a scam?"), "rules_and_facts")
        self.assertEqual(mcp_tools.pick("Which provider is cheapest?", has_plan=False), "rules_and_facts")
        with patch.object(mcp_tools, "_call", side_effect=RuntimeError("down")):
            r = assistant.ask("Is this invoice a scam?", [], None, "English")
        self.assertIn("could not be reached", r["notice"])
        self.assertEqual(r["tools"], [])


if __name__ == "__main__":
    unittest.main()
