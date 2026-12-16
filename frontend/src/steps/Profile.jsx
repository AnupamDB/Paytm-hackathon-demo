import { useState } from "react";
import { Actions, Button, CURRENCIES, Field, Heading, Message, Section, control } from "../ui";

const COUNTRIES = {
  US: ["United States", "USD"], GB: ["United Kingdom", "GBP"], CA: ["Canada", "CAD"], AU: ["Australia", "AUD"],
  NZ: ["New Zealand", "NZD"], IE: ["Ireland", "EUR"], DE: ["Germany", "EUR"], FR: ["France", "EUR"],
  NL: ["Netherlands", "EUR"], IT: ["Italy", "EUR"], ES: ["Spain", "EUR"], SG: ["Singapore", "SGD"],
  CH: ["Switzerland", "CHF"], SE: ["Sweden", "SEK"], JP: ["Japan", "JPY"],
};
const EMPTY = { name: "", city: "", destination: "US", university: "", course: "", expected_fee: "", fee_currency: "USD", expected_date: "" };
const inThirtyDays = () => new Date(Date.now() + 30 * 864e5).toLocaleDateString("en-CA");
const demo = () => ({
  ...EMPTY, name: "Ananya Rao", city: "Mumbai", university: "University of Example", course: "MS Computer Science",
  expected_fee: "15000", expected_date: inThirtyDays(),
});

export default function Profile({ student, save, next }) {
  const [form, setForm] = useState(() =>
    student ? Object.fromEntries(Object.entries(student).map(([k, v]) => [k, v ?? ""])) : EMPTY);
  const [error, setError] = useState("");
  const bind = (name) => ({ name, className: control, value: form[name], onChange: (e) => setForm({ ...form, [name]: e.target.value }) });

  async function submit(e) {
    e.preventDefault();
    try {
      await save({ ...form, expected_fee: String(form.expected_fee).replace(/[,\s]/g, "") || null, expected_date: form.expected_date || null });
      next();
    } catch (err) { setError(err.message); }
  }

  return (
    <>
      <Heading title={student ? "Your study plan" : "Get ready to pay your university fee"}
        aside={!student && <Button onClick={() => setForm(demo())}>Use the demo student</Button>}>
        {student ? "Your invoice is compared with these details." : "Start with where you are going. Your invoice is checked against this."}
      </Heading>
      <form id="profile" onSubmit={submit}>
        <Section title="Student">
          <div className="grid gap-4 sm:grid-cols-[3fr_2fr]">
            <Field label="Full name, as on the passport"><input required maxLength={120} autoComplete="name" {...bind("name")} /></Field>
            <Field label="City in India"><input maxLength={120} autoComplete="address-level2" {...bind("city")} /></Field>
          </div>
        </Section>
        <Section title="Studies">
          <div className="grid gap-4 sm:grid-cols-2 @4xl:grid-cols-[2fr_3fr_3fr]">
            <Field label="Country">
              <select {...bind("destination")} onChange={(e) => setForm({ ...form, destination: e.target.value, fee_currency: COUNTRIES[e.target.value][1] })}>
                {Object.entries(COUNTRIES).map(([code, [name]]) => <option key={code} value={code}>{name}</option>)}
              </select>
            </Field>
            <Field label="University"><input required maxLength={200} {...bind("university")} /></Field>
            <Field label="Course"><input maxLength={200} {...bind("course")} /></Field>
          </div>
        </Section>
        <Section title="Fee" note="A rough idea is fine, or leave it empty.">
          <div className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-4 sm:grid-cols-[6.5rem_2fr_2fr]">
            <Field label="Currency"><select {...bind("fee_currency")}>{CURRENCIES.map((c) => <option key={c}>{c}</option>)}</select></Field>
            <Field label="Expected fee"><input inputMode="decimal" placeholder="15000" {...bind("expected_fee")} /></Field>
            <Field label="Expected payment date" className="max-sm:col-span-2"><input type="date" {...bind("expected_date")} /></Field>
          </div>
        </Section>
        <Message tone="bad">{error}</Message>
      </form>
      <Actions><Button primary type="submit" form="profile">{student ? "Save and continue" : "Create profile"}</Button></Actions>
    </>
  );
}
