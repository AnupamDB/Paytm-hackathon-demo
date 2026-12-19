import { useState } from "react";
import { change, num } from "../api";
import { Actions, Button, Heading, Message, Section } from "../ui";
import Explain from "../Explain";
import Upload from "./Upload";

const GROUPS = [
  ["Safety", "Do this check yourself", "It protects you from fake invoices."],
  ["RBI", "Always needed", "RBI rules require these for every payment."],
  ["Bank", "Your bank will probably ask for these", "Ask your bank which ones it wants."],
];
const PAYERS = [["family", "Parent or family member"], ["student", "The student"]];

export function Issues({ issues }) {
  return issues.map((i) => <Message key={i.text} tone={i.level === "fix" ? "bad" : "warn"}><b>{i.level === "fix" ? "Fix: " : "Check: "}</b>{i.text}</Message>);
}

const MARKS = { ok: ["✓", "text-ok", "Passed"], check: ["!", "text-warn", "Check"], fix: ["✗", "text-bad", "Problem"] };

function Item({ item, ticked, locked, auto, onToggle, onRemove, children }) {
  const { check } = item;
  const bad = check?.status === "fix";
  const fixed = locked || auto || bad || check?.status === "passed";
  const Row = fixed ? "div" : "label";
  const look = bad ? "border-bad bg-bad-pale" : ticked ? "border-ok/40 bg-ok-pale" : "border-edge bg-white";
  return (
    <li className={`rounded-lg border ${look} ${fixed ? "" : "hover:border-brand"}`}>
      <Row className="flex gap-3 p-3">
        {fixed
          ? <span aria-hidden="true" className={`w-6 flex-none text-center font-semibold ${bad ? "text-bad" : "text-ok"}`}>{bad ? "✗" : ticked ? "✓" : "–"}</span>
          : <input type="checkbox" className="size-6 flex-none accent-ok" checked={ticked} onChange={onToggle} />}
        <span className="min-w-0 flex-1">
          <span className="font-medium">{item.name}</span>
          <span className="block text-sm text-soft">{item.why}</span>
          {children}
        </span>
        {auto ? <span className="flex-none text-sm text-ok">Ticked for you</span>
          : check ? <span className={`flex-none text-sm ${bad ? "text-bad" : check.status === "check" ? "text-warn" : "text-ok"}`}>
            {bad ? "Problem found" : check.status === "check" ? "Look at this, then tick" : check.engine === "ai" ? "Read by AI, passed" : "Passed"}</span>
          : fixed && <span className="sr-only">{ticked ? "Ready" : "Not ready"}</span>}
      </Row>
      {check && (
        <div className="px-3 pb-3 pl-12 text-sm">
          <ul>{check.points.map((p) => {
            const [mark, colour, word] = MARKS[p.level];
            return <li key={p.text}><span aria-hidden="true" className={`mr-2 inline-block w-3 text-center font-semibold ${colour}`}>{mark}</span><span className="sr-only">{word}: </span>{p.text}</li>;
          })}</ul>
          {bad && !locked && <p className="mt-1">Upload a corrected one, or remove this one.</p>}
          {!locked && onRemove && <button type="button" className="mt-1 text-brand underline" onClick={onRemove}>Remove this document</button>}
        </div>
      )}
    </li>
  );
}

export default function Documents({ journey, setJourney, status, next, back, goToPayment }) {
  const { invoice, plan, payment } = journey;
  const { payer } = invoice.settings;
  const [ready, setReady] = useState(plan.checklist.filter((d) => d.ticked).map((d) => d.id)); // ticked by hand
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const locked = !!payment;
  const canCancel = payment?.next.includes("cancelled");

  async function update(nextReady, nextPayer = payer) {
    setReady(nextReady);
    try {
      setJourney(await change("POST", "/api/documents/check", { invoice_id: invoice.id, payer: nextPayer, ready: nextReady }));
      setError("");
    } catch (err) { setError(err.message); }
  }
  // After an upload or removal, the server's ticks are the right ones.
  const uploaded = (j) => { setJourney(j); setReady(j.plan.checklist.filter((d) => d.ticked).map((d) => d.id)); };
  async function remove(id) {
    try { uploaded(await change("DELETE", `/api/documents/${invoice.id}/${id}`)); setError(""); } catch (err) { setError(err.message); }
  }
  const isReady = (d) => d.check?.status === "passed" || (ready.includes(d.id) && d.check?.status !== "fix");
  const total = plan.checklist.length;
  const done = plan.checklist.filter(isReady).length;
  const bank = invoice.details;
  const account = [["Name", bank.beneficiary_name], ["IBAN", bank.iban], ["Account", bank.account_number], ["SWIFT/BIC", bank.swift_bic]].filter(([, v]) => v);

  return (
    <>
      <Heading who={["ai", "check", "bank"]} title="Check your paperwork">
        The student or the parent paying can tick this list by hand, or upload made-up documents for the AI to read.
        Your bank makes the official check later.
      </Heading>
      {locked && (
        <div className="mb-6 rounded-lg bg-warn-pale p-4">
          <p><b>This list is locked</b> because you already created a simulated payment for this invoice. {canCancel
            ? "To change the list, cancel that payment first."
            : "That payment has been submitted, so the list can no longer change."}</p>
          <Button className="mt-3" onClick={goToPayment}>Go to the payment</Button>
        </div>
      )}
      {plan.issues.length > 0 && <Section title="Problems found in the invoice"><Issues issues={plan.issues} /></Section>}
      {!locked && <Upload invoiceId={invoice.id} payer={payer} funding={invoice.settings.funding} status={status} onChange={uploaded} busy={busy} setBusy={setBusy} />}
      <Section title={done === total ? `All ${total} items are ready` : `${done} of ${total} items ready`}>
        <div aria-hidden="true" className="mb-5 h-2 overflow-hidden rounded-full bg-line">
          <div className="h-full bg-ok" style={{ width: `${(done / total) * 100}%` }} />
        </div>
        {locked ? <p className="mb-5">Paying: {PAYERS.find(([id]) => id === payer)[1]}</p> : (
          <fieldset disabled={!!busy} className="mb-5">
            <legend className="mb-2">Who is paying?</legend>
            <div className="flex flex-wrap gap-2">
              {PAYERS.map(([id, name]) => (
                <label key={id} className={`flex cursor-pointer items-center gap-2 min-h-12 rounded-lg border px-4 ${payer === id ? "border-brand bg-brand-pale" : "border-edge hover:border-brand"}`}>
                  <input type="radio" name="payer" className="size-4.5 accent-brand" checked={payer === id} onChange={() => update(ready, id)} />{name}
                </label>
              ))}
            </div>
          </fieldset>
        )}
        <fieldset disabled={!!busy} className="min-w-0">
        {GROUPS.map(([source, title, note]) => {
          const items = plan.checklist.filter((d) => d.source === source);
          const left = items.filter((d) => !isReady(d) && !d.check);
          return (
            <section key={source} className="mb-8">
              <div className="mb-2 flex flex-wrap items-end justify-between gap-2">
                <div><h3 className="text-lg font-semibold">{title}</h3><p className="text-[15px] text-soft">{note}</p></div>
                {!locked && source !== "Safety" && left.length > 1 && (
                  <Button small onClick={() => update([...ready, ...left.map((d) => d.id)])}>I have all of these</Button>
                )}
              </div>
              <ul className="grid gap-2">
                {items.map((d) => (
                  <Item key={d.id} item={d} ticked={isReady(d)} locked={locked} onRemove={busy ? null : () => remove(d.id)}
                    auto={d.id === "invoice" && !!invoice.extraction && ready.includes("invoice")}
                    onToggle={(e) => update(e.target.checked ? [...ready, d.id] : ready.filter((x) => x !== d.id))}>
                    {d.id === "beneficiary" && account.length > 0 && (
                      <span className="mt-2 block text-sm">
                        Your invoice says:
                        {account.map(([k, v]) => <span key={k} className="block break-words"><span className="text-soft">{k}:</span> <b className="font-semibold">{v}</b></span>)}
                      </span>
                    )}
                  </Item>
                ))}
              </ul>
            </section>
          );
        })}
        </fieldset>
        <Message tone="bad">{error}</Message>
        <p className="mb-3 text-sm text-soft">Yearly LRS limit: about US${num(Math.round(plan.lrs.total_usd))} of US$250,000 used, including this payment.</p>
        <Explain question="Why are the pending checklist documents needed, and what should I get first?" label="Explain why these are needed" version={ready.join()} />
      </Section>
      <Actions back={back} hint={done < total && "You can tick the rest later. Payment opens when every item is ready."}>
        <Button primary onClick={next}>Continue to your plan</Button>
      </Actions>
    </>
  );
}
