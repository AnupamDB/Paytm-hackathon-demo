import { useEffect, useState } from "react";
import { change, day, download } from "../api";
import { Actions, Button, Heading, Message, Section } from "../ui";

const STATUS = { fix: ["Not ready: there are problems to fix", "bad"], pending: ["Not ready yet: some steps are pending", "warn"],
  ready: ["Ready to take to your bank, which makes the final decision", "good"] };
const PANEL = { good: "bg-ok-pale", warn: "bg-warn-pale", bad: "bg-bad-pale" };

export default function Plan({ journey, setJourney, language, next, back }) {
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
      <Heading who={["explain", "check"]} title="Your payment plan">
        {plan.chosen ? `Paying with ${plan.chosen.provider}.` : "No provider chosen yet."} Keep this page as your guide until the university confirms.
      </Heading>
      <div className={`mb-8 rounded-xl p-5 sm:p-6 ${PANEL[tone]}`}>
        <h2 className="text-xl font-semibold">{text}</h2>
        <p className="mt-2 max-w-[70ch] text-lg whitespace-pre-wrap">{invoice.summary?.text || "Writing your summary…"}</p>
        {invoice.summary && <p className="mt-2 text-sm text-soft">{invoice.summary.ai ? "Written by AI from your plan." : "Written by fixed rules, without AI."}</p>}
      </div>
      <div className="grid gap-x-12 @4xl:grid-cols-2">
        <Section wide title="What to do next">
          <ol className="space-y-3">
            {plan.next_steps.map((s, i) => (
              <li key={s} className="flex gap-3"><span className="grid size-7 flex-none place-items-center rounded-full bg-brand-pale text-sm font-semibold text-brand">{i + 1}</span>{s}</li>
            ))}
          </ol>
        </Section>
        {plan.timeline.length > 0 && (
          <Section wide title="Dates">
            <ol>
              {plan.timeline.map((s, i) => (
                <li key={s.name} className="relative flex gap-4 pb-5 last:pb-0">
                  {i < plan.timeline.length - 1 && <span aria-hidden="true" className="absolute top-3 left-[7px] h-full w-0.5 bg-line" />}
                  <span aria-hidden="true" className={`relative mt-1 size-4 flex-none rounded-full border-2 ${s.late ? "border-bad bg-bad" : i === plan.timeline.length - 1 ? "border-brand bg-brand" : "border-brand bg-white"}`} />
                  <span><time className="block font-semibold tabular-nums">{day(s.date)}</time>{s.name}{s.late && <b className="text-bad"> (running late, do this today)</b>}</span>
                </li>
              ))}
            </ol>
            <p className="mt-4 text-sm text-soft">Dates skip weekends but not bank holidays.</p>
          </Section>
        )}
      </div>
      <Section title="Take it with you" note="For your bank visit and your calendar.">
        <div className="flex flex-wrap gap-3">
          <Button onClick={() => save("report", "payment-report.pdf")}>Download report (PDF)</Button>
          {plan.timeline.length > 0 && <Button onClick={() => save("calendar", "fee-payment.ics")}>Download calendar reminders</Button>}
        </div>
        <Message tone="bad">{error}</Message>
      </Section>
      <Actions back={back}><Button primary onClick={next}>Continue to payment</Button></Actions>
    </>
  );
}
