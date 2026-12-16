import { useState } from "react";
import { change, request } from "../api";
import { Button, Card, Message } from "../ui";

const GOOD = ["passport", "pan-card", "form-a2", "offer-letter", "bank-statement"];
const FAULTY = [["passport-expired", "Expired passport"], ["form-a2-unsigned", "Unsigned Form A2"], ["offer-letter-other-student", "Another student's offer letter"]];

export default function Upload({ invoiceId, payer, funding, status, onChange, busy, setBusy }) {
  const [errors, setErrors] = useState([]);
  const [done, setDone] = useState("");
  const [over, setOver] = useState(false);

  // Each entry is a File, or the name of a sample to fetch first.
  async function check(list) {
    if (!list.length || busy) return;
    const failed = [];
    setErrors([]);
    setDone("");
    for (const [i, entry] of list.entries()) {
      const name = entry.name ?? `${entry}.pdf`;
      setBusy(`Checking ${i + 1} of ${list.length}: ${name}`);
      try {
        const file = entry.name ? entry : await (await request("GET", `/samples/documents/${name}`)).blob();
        const body = new FormData();
        body.append("invoice_id", invoiceId);
        body.append("file", file, name);
        onChange(await change("POST", "/api/documents/upload", body));
      } catch (e) { failed.push(`${name}: ${e.message}`); }
    }
    const read = list.length - failed.length;
    setDone(read ? `${read} ${read === 1 ? "document was" : "documents were"} read. See the results in the list below.` : "");
    setErrors(failed);
    setBusy("");
  }
  const samples = [...GOOD.filter((n) => n !== "bank-statement" || funding !== "loan"),
    ...(funding === "loan" ? ["loan-letter"] : []), ...(payer === "family" ? ["relationship"] : [])];

  return (
    <Card title="Let the AI check your documents (optional)">
      <Message tone="warn"><b>Use made-up documents only.</b> Never upload a real passport or PAN card. The app refuses any file without the words “MADE-UP DEMO DOCUMENT”.</Message>
      <label
        onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); check([...e.dataTransfer.files]); }}
        className={`block rounded-lg border-2 border-dashed px-5 py-6 focus-within:outline-3 focus-within:outline-[#e0a030] ${over ? "border-brand bg-brand-pale" : "border-edge hover:border-brand"}`}>
        <input type="file" multiple disabled={!!busy} className="sr-only" accept=".pdf" onChange={(e) => { check([...e.target.files]); e.target.value = ""; }} />
        <b className="text-brand underline">Choose PDFs</b> or drop them here, all together if you like. Each one is matched to your list.
      </label>
      <div className="mt-4 flex flex-wrap items-center gap-2 text-sm">
        <Button primary disabled={!!busy} onClick={() => check(samples)}>Check all sample documents</Button>
        <span className="text-soft">or try a faulty one:</span>
        {FAULTY.map(([file, label]) => <Button key={file} disabled={!!busy} className="px-3! py-1!" onClick={() => check([file])}>{label}</Button>)}
      </div>
      <Message>{busy || done}</Message>
      {errors.map((e) => <Message key={e} tone="bad">{e}</Message>)}
      <p className="mt-3 text-sm text-soft">
        {status && (status.ai ? `The text is sent to ${status.service} to be read. ` : "No AI key is set, so simple label matching is used. ")}
        Files are not saved, only the details needed for these checks. The samples belong to the demo student, Ananya Rao.
      </p>
    </Card>
  );
}
