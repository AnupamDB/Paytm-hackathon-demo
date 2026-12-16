import { useEffect, useState } from "react";
import { change, day, download, inr, num } from "../api";
import { Button, Card, Heading, Message } from "../ui";

const STATUS = { fix: ["Not ready. There are problems to fix.", "bad"], pending: ["Not ready. Some steps are still pending.", "warn"],
  ready: ["Ready to take to your bank. The bank makes the final checks and decision.", "good"] };

export default function Plan({ journey, setJourney, language, next }) {
  const { invoice, plan } = journey;
  const [error, setError] = useState("");

  async function write() {
    try {
      setJourney(await change("POST", "/api/payment-plan/generate", { invoice_id: invoice.id, language }));
      setError("");
    } catch (err) { setError(err.message); }
  }
  useEffect(() => {
    if (invoice.summary?.language !== language) write();
  }, [language]);

  const save = (kind, name) => download(`/api/payment-plan/${invoice.id}/${kind}`, name).then(() => setError(""), (e) => setError(e.message));
  const [text, tone] = STATUS[plan.status];

  return (
    <>
      <Heading title="Your payment plan">
        {plan.currency} {num(plan.amount)}{plan.due_date && `, due ${day(plan.due_date)}`}
        {plan.chosen && `. About ${inr(plan.chosen.cash_needed)} needed on the day with ${plan.chosen.provider}`}.
      </Heading>
      <Message tone={tone}>{text}</Message>
      <Card title="Where you stand">
        <p className="whitespace-pre-wrap">{invoice.summary?.text || "Writing your summary…"}</p>
        {invoice.summary && <p className="mt-2 text-sm text-soft">{invoice.summary.ai ? "Written by AI from your plan." : "Written by fixed rules, without AI."}</p>}
      </Card>
      <Card title="What to do next">
        <ol className="list-decimal space-y-2 pl-5">{plan.next_steps.map((s) => <li key={s}>{s}</li>)}</ol>
      </Card>
      {plan.timeline.length > 0 && (
        <Card title="Dates">
          <ul>
            {plan.timeline.map((s) => (
              <li key={s.name} className="grid grid-cols-[110px_1fr] gap-3 border-t border-line py-2.5 sm:grid-cols-[140px_1fr]">
                <time className="font-semibold">{day(s.date)}</time>
                <span>{s.name}{s.late && <b className="text-bad"> (running late, do this today)</b>}</span>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-sm text-soft">Dates skip weekends but not bank holidays.</p>
        </Card>
      )}
      <Message tone="bad">{error}</Message>
      <div className="flex flex-wrap gap-3">
        <Button primary onClick={next}>Continue to payment</Button>
        <Button onClick={() => save("report", "payment-report.pdf")}>Download report (PDF)</Button>
        {plan.timeline.length > 0 && <Button onClick={() => save("calendar", "fee-payment.ics")}>Download calendar reminders</Button>}
      </div>
    </>
  );
}
