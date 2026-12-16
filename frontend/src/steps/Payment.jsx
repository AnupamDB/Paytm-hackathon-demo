import { useRef, useState } from "react";
import { change, inr, num } from "../api";
import { Actions, Button, Heading, Message, Section } from "../ui";

const ORDER = ["draft", "ready_for_review", "submitted", "processing", "completed"];
const NAMES = { draft: "Draft", ready_for_review: "Ready for review", submitted: "Submitted", processing: "Processing", completed: "Completed", cancelled: "Cancelled" };
const ACTIONS = { ready_for_review: "Review this payment", submitted: "Submit simulated payment", processing: "Simulate: bank starts processing", completed: "Simulate: payment completes" };
const time = (s) => new Date(s).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

export default function Payment({ journey, setJourney, back }) {
  const { invoice, plan, payment, payments } = journey;
  const key = useRef(crypto.randomUUID()); // the same key is reused if a request is retried
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({});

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
  const advance = (to) => run(async () => {
    setJourney(await change("POST", `/api/payments/${payment.id}/advance`, { to }));
    if (to === "cancelled") key.current = crypto.randomUUID();
  });
  const forward = payment?.next.find((s) => s !== "cancelled");
  const older = payments.filter((p) => p.id !== payment?.id);

  return (
    <>
      <Heading title="Simulated payment">This shows how a partner payment would be tracked. No money is sent.</Heading>
      {!payment ? (
        <Section title="Start the payment">
          {plan.status === "ready"
            ? <p className="text-lg">Pay {plan.currency} {num(plan.amount)} with {plan.chosen.provider}, using {inr(plan.chosen.cash_needed)}.</p>
            : <Message tone="warn">Your plan is not ready yet. First: {plan.next_steps[0]}</Message>}
          <Message tone={message.tone}>{message.text}</Message>
        </Section>
      ) : (
        <Section wide title={payment.reference} note="Simulated payment reference">
          <ol className="mb-7 grid gap-3 sm:grid-cols-5">
            {ORDER.map((s, i) => {
              const event = payment.events.find((e) => e.status === s);
              const current = s === payment.status;
              return (
                <li key={s} aria-current={current ? "step" : undefined}
                  className={`border-t-4 pt-2 ${event ? "border-ok" : "border-line text-soft"} ${current ? "font-semibold" : ""}`}>
                  {i + 1}. {NAMES[s]}
                  <span className="block text-xs font-normal text-soft">{event ? time(event.at) : "Not yet"}</span>
                </li>
              );
            })}
          </ol>
          <dl className="grid grid-cols-[150px_1fr] gap-y-1.5">
            {[["Invoice", payment.invoice_number || "No number"], ["Amount", `${payment.currency} ${num(payment.amount)}`], ["Provider", payment.provider],
              ["Rate", `₹${Number(payment.rate).toFixed(2)}`], ["Money needed", inr(payment.cash_needed)]].map(([a, b]) => (
              <div key={a} className="contents"><dt className="text-soft">{a}</dt><dd>{b}</dd></div>
            ))}
          </dl>
          {payment.status === "completed" && <Message>The simulation is complete. No real money was sent and no university was paid.</Message>}
          <div className="mt-5 flex flex-wrap gap-3">
            {payment.next.includes("cancelled") && <Button disabled={busy} onClick={() => advance("cancelled")}>Cancel this payment</Button>}
            <Button disabled={busy} onClick={() => create(crypto.randomUUID())}>Try paying this invoice again</Button>
          </div>
          <Message tone={message.tone}>{message.text}</Message>
        </Section>
      )}
      {older.length > 0 && (
        <Section title="Earlier simulated payments">
          <ul>{older.map((p) => (
            <li key={p.id} className="flex flex-wrap justify-between gap-x-4 border-t border-line py-2">
              <span>{p.reference}</span><span>{p.currency} {num(p.amount)}</span><span className="text-soft">{NAMES[p.status]}</span>
            </li>))}
          </ul>
        </Section>
      )}
      <Actions back={back} hint="Simulation only. No money is sent.">
        {!payment && <Button primary disabled={busy || plan.status !== "ready"} onClick={() => create(key.current)}>Create simulated payment</Button>}
        {forward && <Button primary disabled={busy} onClick={() => advance(forward)}>{ACTIONS[forward]}</Button>}
      </Actions>
    </>
  );
}
