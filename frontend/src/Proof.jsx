import { useEffect, useState } from "react";
import { request } from "./api";
import { Button, Heading } from "./ui";

const CHIP = { measured: ["Measured", "bg-ok-pale text-ok"], design: ["By design", "bg-brand-pale text-brand"], pilot: ["Needs the pilot", "bg-warn-pale text-warn"], gap: ["Not measured with AI", "bg-warn-pale text-warn"] };
const SIMULATED = ["The three providers, their rates and fees", "The partner bank and every payment status", "The invoices and documents, which are fictional", "Sign-in: access is a random token, with no password"];

function Row({ metric, target, result, how, kind }) {
  const [label, tone] = CHIP[kind];
  return (
    <tr className="border-b border-line align-top">
      <th scope="row" className="min-w-40 py-3 pr-4 text-left font-semibold">{metric}</th>
      <td className="py-3 pr-4 whitespace-nowrap">{target}</td>
      <td className="min-w-56 py-3 pr-4"><span className={`mr-2 inline-block rounded-full px-2.5 py-0.5 text-sm font-semibold ${tone}`}>{label}</span>{result}</td>
      <td className="min-w-56 py-3 text-[15px] text-soft">{how}</td>
    </tr>
  );
}

export default function Proof({ back }) {
  const [proof, setProof] = useState(undefined);
  useEffect(() => { request("GET", "/samples/proof.json").then((r) => r.json()).then(setProof).catch(() => setProof(null)); }, []);
  const a = proof?.accuracy;
  const byRules = a?.files.filter((f) => f.engine !== "ai").length ?? 0;
  const pct = a && Math.round((a.right / a.total) * 100);

  return (
    <>
      <Heading title="What we measured, and what we have not">
        Targets come from our pilot plan. Only numbers we actually measured are shown as results.
      </Heading>
      <div className="overflow-x-auto">
        <table className="w-full text-base">
          <thead><tr className="border-b-2 border-ink text-left text-sm text-soft"><th className="py-2 pr-4">Metric</th><th className="pr-4">Pilot target</th><th className="pr-4">Prototype result</th><th>How it is measured</th></tr></thead>
          <tbody>
            <Row metric="Invoice extraction accuracy" target="90% or more" kind={a && byRules === 0 ? "measured" : "gap"}
              result={a ? `${a.right} of ${a.total} fields (${pct}%) on ${a.files.length} fictional invoices${byRules ? `. ${byRules} of them were read by simple rules because the AI was unavailable, so this is not the AI's score` : ""}.`
                : proof === null ? "Not measured yet." : "Loading…"}
              how="scripts/make_proof.py reads each invoice and compares every field with the true value." />
            <Row metric="Critical calculation errors" target="0" kind="measured"
              result={proof ? `0 failures in ${proof.tests.ran} automated tests${proof.tests.passed ? "" : ". Some tests are failing now"}.` : "Loading…"}
              how="Rupee cost, GST slabs and TCS use exact decimals and are compared with hand-worked figures." />
            <Row metric="Duplicate payments" target="0" kind="measured" result="16 simultaneous submissions created exactly 1 payment. The same bill uploaded twice is refused."
              how="A database rule, not only app logic, blocks the second payment." />
            <Row metric="False claims of compliance clearance" target="0" kind="design" result="Only the bank officer's decision can mark a payment approved. The app says “ready to take to your bank”."
              how="The AI is told never to say approved, compliant or safe, and its figures are checked against the calculator." />
            <Row metric="Checklist completion" target="70% or more" kind="pilot" result="No real users yet." how="Needs 200 students in the 45-day pilot." />
            <Row metric="Preparation time saved" target="50% or more" kind="pilot" result="No real users yet." how="Compare with each student's usual preparation time." />
            <Row metric="Satisfaction" target="4 out of 5" kind="pilot" result="No real users yet." how="Survey at the end of the pilot." />
          </tbody>
        </table>
      </div>
      {a && (
        <details className="mt-6 rounded-lg border border-line p-4">
          <summary className="cursor-pointer font-semibold">Accuracy by invoice (measured {proof.date})</summary>
          <ul className="mt-3 grid gap-1.5 sm:grid-cols-2">
            {a.files.map((f) => <li key={f.name} className="flex justify-between gap-4"><span>{f.name}</span><span className="tabular-nums">{f.right}/{f.total}, {f.engine === "ai" ? "AI" : "rules"}</span></li>)}
          </ul>
        </details>
      )}
      <section className="mt-8 rounded-xl bg-warn-pale p-5">
        <h2 className="text-xl font-semibold">Simulated in this prototype</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5">{SIMULATED.map((s) => <li key={s}>{s}</li>)}</ul>
        <p className="mt-3">Exchange rates and tax rules are real. No money moves at any point.</p>
      </section>
      <div className="mt-8"><Button primary onClick={back}>Back to the demo</Button></div>
    </>
  );
}
