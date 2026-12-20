"""Create fictional invoices, truth.json and made-up checklist documents. Run again to move the due dates forward."""
import json
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "samples"
TODAY = date.today()


def iban(country, body):
    n = int("".join(str(int(c, 36)) for c in body + country + "00"))
    return f"{country}{98 - n % 97:02d}{body}"


def pdf(path, title, lines):
    """Minimal one-page PDF. lines = [(x, y, size, text)]."""
    def esc(s):
        return s.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    ops = "".join(f"BT /F1 {s} Tf {x} {y} Td ({esc(t)}) Tj ET\n" for x, y, s, t in [(50, 780, 18, title), *lines])
    stream = ops.encode("cp1252")
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream),
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"]
    data, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    xref = len(data)
    data += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    data += b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % xref
    path.write_bytes(data)


def column(rows, top=735):
    return [(50, top - 22 * i, 11, r) for i, r in enumerate(rows)]


def main():
    OUT.mkdir(exist_ok=True)
    truth = {}
    demo_due = TODAY + timedelta(days=20)
    uk_due, us_due, de_due, au_due = (TODAY + timedelta(days=d) for d in (40, 25, 33, 12))
    gb = iban("GB", "EXMP00000012345678")
    de = iban("DE", "000000001234567890")
    bad = de[:-1] + str((int(de[-1]) + 1) % 10)

    pdf(OUT / "us-tuition.pdf", "Example University (sample)", column([
        "University: Example University", "Invoice Number: INV-2027-001", "Student Name: Aarav Sharma",
        "Student ID: UE-55120", "Course: MS Computer Science", "Amount Due: USD 15,000.00",
        f"Due Date: {demo_due:%d %B %Y}", "Beneficiary Name: Example University",
        "Bank Name: Example National Bank", "SWIFT: EXMPUS33", "Routing Number: 000000000",
        "Account Number: 000987654321", "Payment Reference: INV-2027-001"]))
    truth["us-tuition.pdf"] = {
        "university_name": "Example University", "student_name": "Aarav Sharma", "invoice_number": "INV-2027-001",
        "amount_due": "15000.00", "currency": "USD", "due_date": str(demo_due),
        "beneficiary_name": "Example University", "swift_bic": "EXMPUS33", "account_number": "000987654321",
        "payment_reference": "INV-2027-001"}

    pdf(OUT / "uk-tuition.pdf", "Northbridge University (sample)", column([
        "Invoice Number: NBU-2027-00418", f"Invoice Date: {TODAY:%d %B %Y}", "Student Name: Rohan Mehta",
        "Student ID: 20418837", "Course: MSc Data Science, January 2027", "Tuition fee: GBP 24,500.00",
        "Scholarship: -GBP 3,000.00", "Deposit received: -GBP 2,000.00", "Amount Due: GBP 19,500.00",
        f"Payment Due Date: {uk_due:%d %B %Y}", "Beneficiary Name: Northbridge University Fees",
        "Bank Name: Example Bank UK", "SWIFT/BIC: EXMPGB2L", f"IBAN: {gb}", "Payment Reference: 20418837-FEES"]))
    truth["uk-tuition.pdf"] = {
        "student_name": "Rohan Mehta", "student_id": "20418837", "invoice_number": "NBU-2027-00418",
        "amount_due": "19500.00", "currency": "GBP", "due_date": str(uk_due),
        "beneficiary_name": "Northbridge University Fees", "swift_bic": "EXMPGB2L", "iban": gb,
        "payment_reference": "20418837-FEES"}

    # Table layout: unusual labels, values in a second column, and credits to ignore.
    rows = [("Statement no.", "LSU-88213"), ("Student", "Diya Krishnan"), ("SID", "L00913442"),
            ("Term", "Spring 2027, MS Computer Science"), ("Tuition", "$21,400.00"), ("Housing", "$5,150.00"),
            ("Less: assistantship credit", "($4,000.00)"), ("PLEASE PAY (US dollars, USD)", "$22,550.00"),
            ("Pay no later than", f"{us_due:%B %d, %Y}"), ("Wire to", "Lakeshore State University Bursar"),
            ("At", "Example National Bank"), ("SWIFT", "EXMPUS33"), ("ABA", "000000000"),
            ("Acct", "000123456789"), ("Quote on wire", "L00913442 SP27")]
    pdf(OUT / "us-statement.pdf", "Lakeshore State University (sample)",
        [cell for i, (a, b) in enumerate(rows) for cell in ((50, 735 - 22 * i, 11, a), (300, 735 - 22 * i, 11, b))])
    truth["us-statement.pdf"] = {
        "student_name": "Diya Krishnan", "student_id": "L00913442", "invoice_number": "LSU-88213",
        "amount_due": "22550.00", "currency": "USD", "due_date": str(us_due),
        "beneficiary_name": "Lakeshore State University Bursar", "swift_bic": "EXMPUS33",
        "account_number": "000123456789", "payment_reference": "L00913442 SP27"}

    pdf(OUT / "germany-wrong-iban.pdf", "Hochschule Beispielstadt (sample)", column([
        "Invoice Number: HB-5521", "Student Name: Kabir Singh", "Student ID: 7719023", "Program: MSc Robotics",
        "Amount Due: EUR 11.904,00", f"Due Date: {de_due:%d.%m.%Y}", "Beneficiary: Hochschule Beispielstadt",
        "Bank: Beispielbank", "BIC: EXMPDEFF", f"IBAN: {bad}"]))
    truth["germany-wrong-iban.pdf"] = {
        "student_name": "Kabir Singh", "student_id": "7719023", "invoice_number": "HB-5521",
        "amount_due": "11904.00", "currency": "EUR", "due_date": str(de_due),
        "beneficiary_name": "Hochschule Beispielstadt", "swift_bic": "EXMPDEFF", "iban": bad}

    img = Image.new("RGB", (1100, 900), "#fbfaf6")
    draw = ImageDraw.Draw(img)
    big, normal = ImageFont.load_default(40), ImageFont.load_default(26)
    draw.text((70, 60), "Southern Cross Institute (sample)", "#222", big)
    for i, row in enumerate(["Invoice Number: SCI-30077", "Student Name: Meera Iyer", "Student ID: S4410926",
                             "Course: Bachelor of Design", "Amount Due: AUD 16,800.00",
                             f"Due Date: {au_due:%d %B %Y}", "Account Name: Southern Cross Institute",
                             "Bank: Example Bank Australia", "SWIFT: EXMPAU2S", "BSB: 000-000",
                             "Account Number: 12345678", "Reference: S4410926"]):
        draw.text((70, 170 + 56 * i), row, "#222", normal)
    img.rotate(1.2, fillcolor="#d8d5cc", expand=True).save(OUT / "australia-photo.png", optimize=True)
    truth["australia-photo.png"] = {
        "student_name": "Meera Iyer", "student_id": "S4410926", "invoice_number": "SCI-30077",
        "amount_due": "16800.00", "currency": "AUD", "due_date": str(au_due),
        "beneficiary_name": "Southern Cross Institute", "swift_bic": "EXMPAU2S", "account_number": "12345678",
        "payment_reference": "S4410926"}
    (OUT / "truth.json").write_text(json.dumps(truth, indent=1), encoding="utf-8")
    make_documents()


def make_documents():
    """Plain text pages for the demo student. They deliberately do not look like official documents."""
    folder = OUT / "documents"
    folder.mkdir(exist_ok=True)

    def day(n):
        return f"{TODAY + timedelta(days=n):%d %B %Y}"

    a2 = ["Remitter Name: Rajesh Sharma", "Purpose: Education abroad, university tuition", "Amount: USD 15,000.00"]
    offer = ["Course: MS Computer Science", "University: Example University", "Decision: Offer of admission"]
    files = {
        "passport": ("Passport", ["Holder Name: Aarav Sharma", "Nationality: Indian", f"Expiry Date: {day(2000)}"]),
        "passport-expired": ("Passport", ["Holder Name: Aarav Sharma", "Nationality: Indian", f"Expiry Date: {day(-40)}"]),
        "pan-card": ("Permanent Account Number", ["Name: Rajesh Sharma", "Number: not printed in this sample"]),
        "form-a2": ("Form A2", [*a2, "Signature: Signed by Rajesh Sharma"]),
        "form-a2-unsigned": ("Form A2", [*a2, "Signature: Not signed"]),
        "offer-letter": ("Offer letter", ["Student Name: Aarav Sharma", *offer]),
        "offer-letter-other-student": ("Offer letter", ["Student Name: Kabir Singh", *offer]),
        "bank-statement": ("Bank statement", ["Account Holder: Rajesh Sharma", f"Statement From: {day(-95)}",
                                              f"Statement To: {day(-5)}", "Bank: Example Bank India"]),
        "relationship": ("Proof of relationship", ["Child Name: Aarav Sharma", "Parent Name: Rajesh Sharma", "Relationship: Father"]),
        "loan-letter": ("Education loan sanction letter", ["Student Name: Aarav Sharma", "Lender: Example Bank India"]),
    }
    for name, (title, rows) in files.items():
        pdf(folder / f"{name}.pdf", f"{title} (sample)",
            column(["MADE-UP DEMO DOCUMENT. Not real and not valid for any use.", "", *rows]))

    # One folder with only Aarav's correct papers, ready to upload by hand.
    import shutil
    mine = OUT / "aarav-correct"
    shutil.rmtree(mine, ignore_errors=True)
    mine.mkdir()
    shutil.copy(OUT / "us-tuition.pdf", mine / "0-invoice.pdf")
    for i, name in enumerate(["passport", "pan-card", "form-a2", "offer-letter", "bank-statement", "relationship", "loan-letter"], 1):
        shutil.copy(folder / f"{name}.pdf", mine / f"{i}-{name}.pdf")


if __name__ == "__main__":
    main()
