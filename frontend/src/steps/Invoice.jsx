import { useState } from "react";
import { change, request } from "../api";
import { Actions, Button, CURRENCIES, Field, Heading, Message, Section, control } from "../ui";

const SAMPLES = [["us-tuition.pdf", "US tuition, $15,000"], ["uk-tuition.pdf", "UK tuition"], ["us-statement.pdf", "Table-style statement"],
  ["germany-wrong-iban.pdf", "Invoice with a wrong IBAN"], ["australia-photo.png", "Photo of an invoice"]];
// [name in the form, label, name in the extraction when different]
const FIELDS = [["amount", "Amount due", "amount_due"], ["currency", "Currency"], ["due_date", "Due date"],
  ["invoice_number", "Invoice number"], ["university_name", "University"], ["student_name", "Student"],
  ["beneficiary_name", "Receiving account name"], ["swift_bic", "SWIFT/BIC code"], ["iban", "IBAN"],
  ["account_number", "Account number"], ["routing_code", "Sort, routing or BSB code"], ["payment_reference", "Payment reference"]];

function DetailsForm({ invoice, locked, setJourney, next }) {
  const [edited, setEdited] = useState({});
  const [error, setError] = useState("");
  const found = invoice.extraction?.fields;

  async function confirm(e) {
    e.preventDefault();
    const v = Object.fromEntries(new FormData(e.target));
    try {
      setJourney(await change("PUT", `/api/invoices/${invoice.id}`, { ...v, amount: v.amount.replace(/[,\s]/g, ""), due_date: v.due_date || null }));
      next();
    } catch (err) { setError(err.message); }
  }

  return (
    <form id="details" onSubmit={confirm} autoComplete="off">
      <fieldset disabled={locked} className="grid items-start gap-4 sm:grid-cols-2">
        {FIELDS.map(([name, label, source = name]) => {
          const field = found?.[source];
          const known = !edited[name] && field;
          const note = known && (field.note || (field.status === "found" ? "Found in the invoice" : "Not found in the invoice"));
          const props = {
            name, defaultValue: invoice.details?.[name] ?? field?.value ?? "", onChange: () => setEdited({ ...edited, [name]: true }),
            className: `${control} ${known && field.status === "check" ? "border-warn! bg-warn-pale!" : ""}`,
          };
          return (
            <Field key={name} label={label} note={note} tone={field?.status}>
              {name === "currency"
                ? <select required {...props}><option value="">Choose</option>{CURRENCIES.map((c) => <option key={c}>{c}</option>)}</select>
                : <input {...props} type={name === "due_date" ? "date" : "text"} required={name === "amount"} maxLength={300} />}
            </Field>
          );
        })}
      </fieldset>
      <Message tone="bad">{error}</Message>
      {locked && <Message tone="info">This invoice has a simulated payment, so its details are locked.</Message>}
    </form>
  );
}

export default function Invoice({ journey, setJourney, status, preview, setPreview, next, back }) {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [over, setOver] = useState(false);
  const { invoice } = journey;

  async function upload(file) {
    if (!file || busy) return;
    setBusy(`Reading ${file.name}…`);
    setError("");
    try {
      const body = new FormData();
      body.append("file", file);
      const uploaded = await change("POST", "/api/invoices/upload", body);
      setPreview({ id: uploaded.invoice.id, url: URL.createObjectURL(file), image: file.type.startsWith("image/") });
      setJourney(uploaded);
      setJourney(await change("POST", `/api/invoices/${uploaded.invoice.id}/extract`));
    } catch (err) { setError(err.message); }
    setBusy("");
  }

  async function sample(name) {
    try {
      const blob = await (await request("GET", "/samples/" + name)).blob();
      upload(new File([blob], name, { type: blob.type }));
    } catch (err) { setError(err.message); }
  }

  const checks = Object.values(invoice?.extraction?.fields ?? {}).filter((f) => f.status === "check").length;
  const shown = preview?.id === invoice?.id && preview;

  return (
    <>
      <Heading who={["ai", "you"]} title="Add your university invoice">Upload it, then compare what was read with the original.</Heading>
      <Section title="Upload" note="PDF or photo, up to 8 MB.">
        <label
          onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files[0]); }}
          className={`block rounded-xl border-2 border-dashed px-5 py-8 text-center text-lg focus-within:outline-3 focus-within:outline-[#e0a030] ${over ? "border-brand bg-brand-pale" : "border-edge hover:border-brand"}`}>
          <input type="file" className="sr-only" accept=".pdf,image/png,image/jpeg,image/webp"
            onChange={(e) => { upload(e.target.files[0]); e.target.value = ""; }} />
          <b className="text-brand underline">Choose an invoice</b> or drop it here
        </label>
        <p className="my-3 text-[15px] text-soft">
          {status && (status.ai ? `The invoice is sent to ${status.service} to be read. ` : status.problem ? `${status.problem} Simple rules are used instead, so check every field. ` : "No AI key is set, so only simple invoices can be read. ")}
          The file is deleted from this server once it is read. The details you confirm are kept until you delete your data.
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1">Or try a sample:</span>
          {SAMPLES.map(([file, label]) => <Button key={file} disabled={!!busy} small onClick={() => sample(file)}>{label}</Button>)}
        </div>
        <Message tone="info">{busy}</Message>
        <Message tone="bad">{error}</Message>
      </Section>
      {invoice && !busy && (
        <Section wide title="Payment details" note={invoice.extraction && "Compare each field with the invoice. Correct anything that is wrong."}>
          <Message tone="warn">
            {!invoice.extraction ? "Type in the details from your invoice."
              : invoice.extraction.notice || (checks > 0 && `${checks} highlighted ${checks === 1 ? "field needs" : "fields need"} checking.`)}
          </Message>
          <div className={shown ? "grid gap-8 @4xl:grid-cols-2" : ""}>
            {shown && (
              <div>
                {shown.image
                  ? <img src={shown.url} alt="Your invoice" className="w-full rounded border border-line" />
                  : <iframe src={shown.url} title="Your invoice" className="hidden h-[620px] w-full rounded-lg border border-line @4xl:block" />}
                <a href={shown.url} target="_blank" rel="noreferrer" className="mt-2 inline-block text-brand underline">Open the invoice in a new tab</a>
              </div>
            )}
            <DetailsForm key={`${invoice.id}-${!!invoice.extraction}`} invoice={invoice} locked={!!journey.payment} setJourney={setJourney} next={next} />
          </div>
        </Section>
      )}
      <Actions back={back}>
        {invoice && !busy && (journey.payment
          ? <Button primary onClick={next}>Continue</Button>
          : <Button primary type="submit" form="details">I checked these details. Continue</Button>)}
      </Actions>
    </>
  );
}
