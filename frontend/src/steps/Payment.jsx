import { useRef, useState } from "react";
import { change, inr, num } from "../api";
import { Actions, Button, Heading, Message, Section, control } from "../ui";

const NAMES = { draft: "Draft", ready_for_review: "Ready for review", submitted: "Sent to bank", approved: "Bank approved", changes_requested: "Changes requested",
  rejected: "Rejected", processing: "Processing", completed: "Completed", cancelled: "Cancelled" };
const ORDER = ["draft", "ready_for_review", "submitted", "approved", "processing", "completed"];
const DECISIONS = ["approved", "changes_requested", "rejected"];
const AT = { draft: 0, ready_for_review: 0, submitted: 1, approved: 1, changes_requested: 1, rejected: 1, processing: 2, completed: 3 }; // where the money is
const CHANGES = ["A document is unclear or unreadable", "Names do not match across documents", "Proof of funds is needed", "Other, the officer will explain"];
const REJECTS = ["The purpose is not supported by the documents", "The receiving account could not be verified", "Against the bank's policy"];
const time = (s) => new Date(s).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

/** The money's route. The partner bank is the stop where a person decides. */
function MoneyRoute({ status, city, university }) {
  const at = AT[status] ?? 0;
  const stuck = status === "rejected" ? "border-bad bg-bad text-white" : status === "changes_requested" ? "border-warn bg-warn text-white" : "";
  const nodes = [[city || "India", "Payer's account"], ["Authorised bank", "Simulated partner"], ["Overseas bank", "Correspondent"], [university, "Receives the fee"]];
  return (
    <ol aria-label="Route of the money" className="relative mb-7 grid grid-cols-4 gap-1">
      <li aria-hidden="true" className="absolute top-5 right-[12.5%] left-[12.5%] h-1 rounded-full bg-line">
        <div className={`h-full rounded-full ${stuck ? "bg-edge" : "bg-brand"} motion-safe:transition-[width] motion-safe:duration-700`} style={{ width: `${(at / 3) * 100}%` }} />
      </li>
      {nodes.map(([name, sub], i) => {
        const here = i === at && status !== "completed";
        const dot = here ? stuck || "border-sun bg-sun text-ink" : i <= at ? "border-brand bg-brand text-white" : "border-edge bg-white text-soft";
        return (
          <li key={name} className="relative text-center">
            <span className={`relative mx-auto grid size-10 place-items-center rounded-full border-2 font-semibold ${dot} ${here && !stuck && status === "submitted" ? "motion-safe:animate-pulse" : ""}`}>
              {i < at || status === "completed" ? "✓" : status === "rejected" && here ? "✗" : i + 1}
            </span>
            <p className="mt-1.5 text-[15px] leading-tight font-semibold text-balance">{name}</p>
            <p className="text-sm text-soft max-sm:hidden">{sub}</p>
          </li>
        );
      })}
    </ol>
  );
}

function CaseFile({ journey }) {
  const { invoice, plan, payment } = journey;
  const reading = plan.checklist.filter((d) => d.check?.status === "passed").length;
  const ticked = plan.checklist.filter((d) => d.ready && d.check?.status !== "passed").length;
  const rows = [
    ["Case", payment.reference],
    ["Remittance", `${payment.currency} ${num(payment.amount)} to ${invoice.details.beneficiary_name}`],
    ["Rate quoted", `₹${Number(payment.rate).toFixed(2)} by ${payment.provider}, ${inr(payment.cash_needed)} needed in total`],
    ["Yearly LRS use", `About US$${num(Math.round(plan.lrs.total_usd))} of US$250,000, including this payment`],
    ["Documents", `${reading} read by AI and passed, ${ticked} ticked by the payer, ${plan.checklist.length} needed`],
    ["Problems flagged", plan.issues.length ? `${plan.issues.length}, see the plan` : "None"],
  ];
  return (
    <div className="rounded-xl border-2 border-ink p-5">
      <h3 className="text-lg font-semibold">Case file prepared by EduForex AI</h3>
      <dl className="mt-3 grid gap-x-6 gap-y-2 sm:grid-cols-[150px_1fr]">
        {rows.map(([k, v]) => <div key={k} className="contents"><dt className="text-soft">{k}</dt><dd className="font-medium">{v}</dd></div>)}
      </dl>
      <p className="mt-4 text-[15px] text-soft">The bank still runs its own KYC, sanctions and FEMA checks. This file only saves its officer time.</p>
    </div>
  );
}

export default function Payment({ journey, setJourney, back, goToDocuments }) {
  const { invoice, plan, payment, payments, student } = journey;
  const key = useRef(crypto.randomUUID()); // the same key is reused if a request is retried
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({});
  const [view, setView] = useState("student");
  const [reason, setReason] = useState({ changes_requested: CHANGES[0], rejected: REJECTS[0] });
  const latest = payments.find((p) => p.invoice_id === invoice.id);
  const rejected = !payment && latest?.status === "rejected" ? latest : null;

  async function run(action) {
    setBusy(true);
    setMessage({});
    try { await action(); } catch (e) { setMessage({ tone: e.message.startsWith("Duplicate") ? "warn" : "bad", text: e.message }); }
    setBusy(false);
  }
  const create = (k) => run(async () => {
    const r = await change("POST", "/api/payments/simulate", { invoice_id: invoice.id }, { "Idempotency-Key": k });
    setJourney(r.journey);
  });
  const advance = (to, note = "") => run(async () => {
    setJourney(await change("POST", `/api/payments/${payment.id}/advance`, { to, note }));
    if (to === "cancelled") key.current = crypto.randomUUID();
  });
  const fix = () => run(async () => {
    setJourney(await change("POST", `/api/payments/${payment.id}/advance`, { to: "cancelled" }));
    key.current = crypto.randomUUID();
    goToDocuments();
  });

  const status = payment?.status;
  const decision = payment?.events.find((e) => DECISIONS.includes(e.status));
  const track = ORDER.map((s) => (s === "approved" && decision ? decision.status : s));
  const earlier = payments.filter((p) => p.id !== payment?.id && p.id !== rejected?.id);
  const bank = view === "bank" && payment;

  const next = { draft: ["ready_for_review", "Review this payment"], ready_for_review: ["submitted", "Send to the partner bank (simulated)"] }[status];
  const NEXT_NODE = { processing: "Partner update: university credited", approved: "Partner update: money sent to the overseas bank" };

  return (
    <>
      <Heading who={["bank"]} title="Payment and tracking"
        aside={payment && (
          <div role="group" aria-label="Whose screen" className="flex rounded-lg border border-edge p-1">
            {[["student", "Student's view"], ["bank", "Bank officer's desk"]].map(([id, label]) => (
              <button key={id} aria-pressed={view === id} onClick={() => setView(id)}
                className={`min-h-10 rounded-md px-3.5 font-semibold ${view === id ? "bg-brand text-white" : "hover:bg-brand-pale"}`}>{label}</button>
            ))}
          </div>
        )}>
        {bank ? "You are playing the partner bank's officer. This is a simulation, not a real bank." : "This shows how a partner bank would take over. No money is sent."}
      </Heading>

      {!payment ? (
        <Section title="Start the payment">
          {rejected && <Message tone="bad">The partner bank rejected the last attempt{decision?.note || rejected.events.at(-1).note ? `: ${rejected.events.at(-1).note}` : ""}. Fix the cause with your bank, then try again.</Message>}
          {plan.status === "ready"
            ? <p className="text-lg">Pay {plan.currency} {num(plan.amount)} with {plan.chosen.provider}, using {inr(plan.chosen.cash_needed)}.</p>
            : <Message tone="warn">Your plan is not ready yet. First: {plan.next_steps[0]}</Message>}
          <Message tone={message.tone}>{message.text}</Message>
        </Section>
      ) : (
        <Section wide title={payment.reference} note="Simulated payment reference">
          <MoneyRoute status={status} city={student.city} university={student.university} />
          <ol className="mb-7 grid gap-3 sm:grid-cols-6">
            {track.map((s, i) => {
              const event = payment.events.find((e) => e.status === s);
              const bad = event && (s === "rejected" ? "border-bad" : s === "changes_requested" ? "border-warn" : "");
              return (
                <li key={s} aria-current={s === status ? "step" : undefined}
                  className={`border-t-4 pt-2 ${event ? bad || "border-ok" : "border-line text-soft"} ${s === status ? "font-semibold" : ""}`}>
                  {i + 1}. {NAMES[s]}
                  <span className="block text-xs font-normal text-soft">{event ? time(event.at) : "Not yet"}</span>
                </li>
              );
            })}
          </ol>

          {bank ? (
            <div className="grid gap-5">
              <CaseFile journey={journey} />
              {status === "submitted" ? (
                <div className="grid gap-4 md:grid-cols-3">
                  <div className="rounded-xl border border-line p-4">
                    <h3 className="font-semibold">Approve</h3>
                    <p className="mb-3 text-[15px] text-soft">The file looks complete and the bank's own checks passed.</p>
                    <Button primary disabled={busy} className="w-full" onClick={() => advance("approved")}>Approve</Button>
                  </div>
                  {[["changes_requested", "Ask for changes", CHANGES, "The student fixes the items and sends it again."], ["rejected", "Reject", REJECTS, "The payment ends. The student can try again."]].map(([to, title, list, help]) => (
                    <div key={to} className="rounded-xl border border-line p-4">
                      <h3 className="font-semibold">{title}</h3>
                      <p className="mb-2 text-[15px] text-soft">{help}</p>
                      <select aria-label={`Reason for: ${title}`} className={`${control} mt-0 mb-3`} value={reason[to]} onChange={(e) => setReason({ ...reason, [to]: e.target.value })}>
                        {list.map((r) => <option key={r}>{r}</option>)}
                      </select>
                      <Button disabled={busy} className="w-full" onClick={() => advance(to, reason[to])}>{title}</Button>
                    </div>
                  ))}
                </div>
              ) : NEXT_NODE[status] ? (
                <Button primary disabled={busy} className="justify-self-start" onClick={() => advance(status === "approved" ? "processing" : "completed")}>{NEXT_NODE[status]}</Button>
              ) : (
                <Message tone="info">{status === "completed" ? "Completed. In real life, the bank would now share proof of payment." : status === "draft" || status === "ready_for_review" ? "Nothing has reached the bank yet. The student has to send it first." : "No decision is needed from the bank right now."}</Message>
              )}
              <Message tone={message.tone}>{message.text}</Message>
            </div>
          ) : (
            <>
              <dl className="grid grid-cols-[130px_1fr] gap-y-1.5 sm:grid-cols-[150px_1fr]">
                {[["Invoice", payment.invoice_number || "No number"], ["Amount", `${payment.currency} ${num(payment.amount)}`], ["Provider", payment.provider],
                  ["Rate", `₹${Number(payment.rate).toFixed(2)}`], ["Money needed", inr(payment.cash_needed)]].map(([a, b]) => (
                  <div key={a} className="contents"><dt className="text-soft">{a}</dt><dd>{b}</dd></div>
                ))}
              </dl>
              {status === "submitted" && <Message tone="info">Waiting for the partner bank to decide. In this demo, open the bank officer's desk and make the decision yourself.</Message>}
              {status === "approved" && <Message>The partner bank approved this payment. Next it sends the money.</Message>}
              {status === "changes_requested" && <Message tone="warn"><b>The partner bank asks for changes:</b> {decision.note || "see your documents"}. Cancel this payment, fix the items, and send it again.</Message>}
              {status === "completed" && <Message>The simulation is complete. No real money was sent and no university was paid.</Message>}
              <div className="mt-5 flex flex-wrap gap-3">
                {payment.next.includes("cancelled") && status !== "changes_requested" && <Button disabled={busy} onClick={() => advance("cancelled")}>Cancel this payment</Button>}
                <Button disabled={busy} onClick={() => create(crypto.randomUUID())}>Try paying this invoice again</Button>
              </div>
              <Message tone={message.tone}>{message.text}</Message>
            </>
          )}
        </Section>
      )}

      {earlier.length > 0 && (
        <Section title="Earlier simulated payments">
          <ul>{earlier.map((p) => (
            <li key={p.id} className="flex flex-wrap justify-between gap-x-4 border-t border-line py-2">
              <span>{p.reference}</span><span>{p.currency} {num(p.amount)}</span><span className="text-soft">{NAMES[p.status]}</span>
            </li>))}
          </ul>
        </Section>
      )}

      <Actions back={back} hint="Simulation only. No money is sent.">
        {!payment && <Button primary disabled={busy || plan.status !== "ready"} onClick={() => create(rejected ? crypto.randomUUID() : key.current)}>Create simulated payment</Button>}
        {payment && !bank && next && <Button primary disabled={busy} onClick={() => advance(next[0])}>{next[1]}</Button>}
        {payment && !bank && ["submitted", "approved", "processing"].includes(status) && <Button primary onClick={() => setView("bank")}>Open the bank officer's desk</Button>}
        {payment && !bank && status === "changes_requested" && <Button primary disabled={busy} onClick={fix}>Cancel and fix the items</Button>}
        {bank && <Button primary onClick={() => setView("student")}>Back to the student's view</Button>}
      </Actions>
    </>
  );
}
