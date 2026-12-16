import { useState } from "react";
import { Bar, BarChart, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { change, day, inr, num } from "../api";
import { Button, Card, Field, Heading, Message, control, grid } from "../ui";
import Explain from "../Explain";

const PARTS = [["margin_cost", "Hidden in the exchange rate", "#257de0"], ["fee", "Provider's fee", "#f47230"], ["gst", "GST", "#00b894"]];

function ExtraCostChart({ quotes }) {
  const data = quotes.map((q) => ({
    name: q.provider, total: Number(q.above_mid_market), ...Object.fromEntries(PARTS.map(([k]) => [k, Number(q[k])])),
  }));
  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={data} layout="vertical" margin={{ right: 64 }} barSize={22}>
        <XAxis type="number" hide />
        <YAxis type="category" dataKey="name" width={110} axisLine={false} tickLine={false} tick={{ fill: "#16241f", fontSize: 13 }} />
        <Tooltip cursor={{ fill: "#eef2f0" }} formatter={(v) => inr(v)} itemStyle={{ color: "#16241f" }} />
        <Legend itemSorter={null} formatter={(t) => <span className="text-sm text-ink">{t}</span>} />
        {PARTS.map(([key, label, color], i) => (
          <Bar key={key} dataKey={key} name={label} stackId="cost" fill={color} stroke="#fff" strokeWidth={2} isAnimationActive={false}
            radius={i === PARTS.length - 1 ? [0, 4, 4, 0] : 0}>
            {i === PARTS.length - 1 && <LabelList dataKey="total" position="right" formatter={inr} fill="#16241f" fontSize={13} />}
          </Bar>
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

export default function Forex({ journey, setJourney, next }) {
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
      <Heading title="What it costs in rupees">
        {plan.currency} {num(plan.amount)} × ₹{Number(plan.mid_rate).toFixed(2)} is {inr(best.at_mid_market)} at the mid-market rate. Providers add to that.
      </Heading>
      <Message tone="warn">These three quotes are simulated. No real provider is connected.</Message>
      <Card title={`Choosing well saves ${inr(worst.cost - best.cost)}`}>
        <p className="text-soft">Extra cost above the mid-market rate, by provider</p>
        <ExtraCostChart quotes={plan.quotes} />
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-[13px] tabular-nums sm:text-base">
            <thead>
              <tr className="border-b border-edge align-bottom">
                <td />
                {plan.quotes.map((q, i) => (
                  <th key={q.provider} scope="col" className={`px-1.5 py-2 text-right font-semibold sm:px-3 ${q.provider === settings.provider ? "bg-brand-pale" : ""}`}>
                    {q.provider}<span className="block text-xs font-normal text-soft">{i === 0 && "Lowest cost. "}{q.speed}</span>
                  </th>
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
              <tr>
                <td />
                {plan.quotes.map((q) => (
                  <td key={q.provider} className={`px-1 py-3 text-right sm:px-3 ${q.provider === settings.provider ? "bg-brand-pale" : ""}`}>
                    <Button disabled={locked} aria-pressed={q.provider === settings.provider} aria-label={`Choose ${q.provider}`} className="px-2! py-1! sm:px-3!"
                      primary={q.provider === settings.provider} onClick={() => update({ provider: q.provider })}>
                      {q.provider === settings.provider ? "Chosen" : "Choose"}
                    </Button>
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-sm text-soft">
          Overseas banks may deduct extra charges. Mid-market rate:{" "}
          {plan.rate_live ? `European Central Bank, ${day(plan.rate_date)}.` : `saved on ${day(plan.rate_date)} because live rates are unavailable.`}
        </p>
        <Explain question="Why do these quotes cost different amounts, and which costs least overall?" label="Explain the difference" version={JSON.stringify(settings)} />
      </Card>
      <Card title="Things that change the tax">
        <fieldset disabled={locked} className={grid}>
          <Field label="Where is the money from?">
            <select className={control} value={settings.funding} onChange={(e) => update({ funding: e.target.value })}>
              <option value="own">Savings or income</option><option value="loan">Education loan</option>
            </select>
          </Field>
          <Field label="Already sent abroad by this payer since 1 April (₹)">
            <input className={control} inputMode="decimal" defaultValue={Number(settings.already_sent_inr) || ""} placeholder="0"
              onBlur={(e) => update({ already_sent_inr: e.target.value.replace(/[,\s₹]/g, "") || "0" })} />
          </Field>
        </fieldset>
        <Message tone="bad">{error}</Message>
      </Card>
      <Button primary disabled={!plan.chosen} onClick={next}>{plan.chosen ? "Continue to documents" : "Choose a provider to continue"}</Button>
    </>
  );
}
