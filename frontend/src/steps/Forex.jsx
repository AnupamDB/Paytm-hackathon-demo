import { useState } from "react";
import { Bar, BarChart, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { change, day, inr, num } from "../api";
import { Actions, Button, Field, Heading, Message, Section, control } from "../ui";
import Explain from "../Explain";

const PARTS = [["margin_cost", "Hidden in the exchange rate", "#257de0"], ["fee", "Provider's fee", "#f47230"], ["gst", "GST", "#00b894"]];

function ExtraCostChart({ quotes }) {
  const data = quotes.map((q) => ({
    name: q.provider, total: Number(q.above_mid_market), ...Object.fromEntries(PARTS.map(([k]) => [k, Number(q[k])])),
  }));
  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={data} layout="vertical" margin={{ right: 72 }} barSize={22}>
        <XAxis type="number" hide />
        <YAxis type="category" dataKey="name" width={160} axisLine={false} tickLine={false} tick={{ fill: "#12182b", fontSize: 14 }} />
        <Tooltip cursor={{ fill: "#f4f5f8" }} formatter={(v) => inr(v)} itemStyle={{ color: "#12182b" }} />
        <Legend itemSorter={null} formatter={(t) => <span className="text-sm text-ink">{t}</span>} />
        {PARTS.map(([key, label, color], i) => (
          <Bar key={key} dataKey={key} name={label} stackId="cost" fill={color} stroke="#fff" strokeWidth={2} isAnimationActive={false}
            radius={i === PARTS.length - 1 ? [0, 4, 4, 0] : 0}>
            {i === PARTS.length - 1 && <LabelList dataKey="total" position="right" formatter={inr} fill="#12182b" fontSize={14} />}
          </Bar>
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

export default function Forex({ journey, setJourney, next, back }) {
  const { invoice, plan } = journey;
  const { settings } = invoice;
  const [error, setError] = useState("");
  const locked = !!journey.payment;
  const [best, worst] = [plan.quotes[0], plan.quotes.at(-1)];

  async function update(values) {
    const { already_sent_inr, funding, provider } = { ...settings, ...values };
    try {
      setJourney(await change("POST", "/api/forex/compare", { invoice_id: invoice.id, already_sent_inr, funding, provider }));
      setError("");
    } catch (err) { setError(err.message); }
  }

  const row = (label, key, strong, format = inr) => (
    <tr className={strong ? "border-b border-edge font-semibold" : "border-b border-line"}>
      <th scope="row" className={`min-w-24 py-2 pr-2 text-left ${strong ? "" : "font-normal"}`}>{label}</th>
      {plan.quotes.map((q) => (
        <td key={q.provider} className={`px-1.5 py-2 text-right sm:px-3 ${q.provider === settings.provider ? "bg-brand-pale" : ""}`}>{format(q[key])}</td>
      ))}
    </tr>
  );

  return (
    <>
      <Heading who={["calc"]} title="What it costs in rupees">
        {plan.currency} {num(plan.amount)} × ₹{Number(plan.mid_rate).toFixed(2)} is {inr(best.at_mid_market)} at the mid-market rate. Providers add to that.
      </Heading>
      <Section wide title={`Choosing well saves ${inr(worst.cost - best.cost)}`} note="These three quotes are simulated. No real provider is connected.">
        <div className="grid gap-4 @2xl:grid-cols-3">
          {plan.quotes.map((q, i) => {
            const chosen = q.provider === settings.provider;
            return (
              <div key={q.provider} className={`flex flex-col rounded-xl border-2 p-5 ${chosen ? "border-brand bg-brand-pale" : "border-line"}`}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <h3 className="text-lg leading-tight font-semibold">{q.provider}</h3>
                  {i === 0 && <span className="rounded-full bg-ok-pale px-2.5 py-0.5 text-sm font-semibold text-ok">Lowest cost</span>}
                </div>
                <p className="mt-3 text-3xl leading-none font-bold tracking-tight tabular-nums">{inr(q.cost)}</p>
                <p className="mt-1.5 text-[15px] text-soft">total cost, {inr(q.above_mid_market)} above the mid-market rate</p>
                <p className="mt-1 mb-5 text-[15px] text-soft">{q.speed}</p>
                <Button disabled={locked} aria-pressed={chosen} aria-label={`Choose ${q.provider}`} primary={chosen} className="mt-auto w-full"
                  onClick={() => update({ provider: q.provider })}>{chosen ? "✓ Chosen" : "Choose"}</Button>
              </div>
            );
          })}
        </div>
        <Message tone="bad">{error}</Message>
      </Section>
      <Section title="Your tax details" note="These change the TCS you pay up front.">
        <fieldset disabled={locked} className="grid items-end gap-4 sm:grid-cols-2">
          <Field label="Where is the money from?">
            <select className={control} value={settings.funding} onChange={(e) => update({ funding: e.target.value })}>
              <option value="own">Savings or income</option><option value="loan">Education loan</option>
            </select>
          </Field>
          <Field label="Already sent abroad since 1 April (₹)">
            <input className={control} inputMode="decimal" defaultValue={Number(settings.already_sent_inr) || ""} placeholder="0"
              onBlur={(e) => update({ already_sent_inr: e.target.value.replace(/[,\s₹]/g, "") || "0" })} />
          </Field>
        </fieldset>
      </Section>
      <Section title="Where the extra cost comes from" note="Above the mid-market rate, by provider.">
        <ExtraCostChart quotes={plan.quotes} />
        <Explain question="Why do these quotes cost different amounts, and which costs least overall?" label="Explain the difference" version={JSON.stringify(settings)} />
      </Section>
      <Section title="Full breakdown">
        <div className="overflow-x-auto">
          <table className="w-full text-[13px] tabular-nums sm:text-base">
            <thead>
              <tr className="border-b border-edge align-bottom">
                <td />
                {plan.quotes.map((q) => (
                  <th key={q.provider} scope="col" className={`px-1.5 py-2 text-right font-semibold sm:px-3 ${q.provider === settings.provider ? "bg-brand-pale" : ""}`}>{q.provider}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {row(`Rate for 1 ${plan.currency}`, "rate", false, (x) => "₹" + Number(x).toFixed(2))}
              {row("Converted amount", "converted")}
              {row("Provider's fee", "fee")}
              {row("GST", "gst")}
              {row("Total cost", "cost", true)}
              {row("TCS, claimable in your tax return", "tcs")}
              {row("Money needed on the day", "cash_needed", true)}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-[15px] text-soft">
          Overseas banks may deduct extra charges. Mid-market rate:{" "}
          {plan.rate_live ? `European Central Bank, ${day(plan.rate_date)}.` : `saved on ${day(plan.rate_date)} because live rates are unavailable.`}
        </p>
      </Section>
      <Actions back={back} hint={!plan.chosen && "Choose a provider to continue."}>
        <Button primary disabled={!plan.chosen} onClick={next}>Continue to documents</Button>
      </Actions>
    </>
  );
}
