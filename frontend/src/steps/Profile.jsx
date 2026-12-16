import { useState } from "react";
import { Button, Card, CURRENCIES, Field, Heading, Message, control, grid } from "../ui";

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
      <Heading title={student ? "Your study plan" : "Get ready to pay your university fee"}>
        {student ? "Your invoice is compared with these details." : "Tell us where you are going. Your invoice is checked against this later."}
      </Heading>
      <Card>
        <form onSubmit={submit}>
          <div className={grid}>
            <Field label="Your full name, as on your passport"><input required maxLength={120} {...bind("name")} /></Field>
            <Field label="City in India"><input maxLength={120} {...bind("city")} /></Field>
            <Field label="Destination country">
              <select {...bind("destination")} onChange={(e) => setForm({ ...form, destination: e.target.value, fee_currency: COUNTRIES[e.target.value][1] })}>
                {Object.entries(COUNTRIES).map(([code, [name]]) => <option key={code} value={code}>{name}</option>)}
              </select>
            </Field>
            <Field label="University"><input required maxLength={200} {...bind("university")} /></Field>
            <Field label="Course"><input maxLength={200} {...bind("course")} /></Field>
            <Field label="Fee currency"><select {...bind("fee_currency")}>{CURRENCIES.map((c) => <option key={c}>{c}</option>)}</select></Field>
            <Field label="Expected tuition fee (optional)"><input inputMode="decimal" {...bind("expected_fee")} /></Field>
            <Field label="Expected payment date (optional)"><input type="date" {...bind("expected_date")} /></Field>
          </div>
          <Message tone="bad">{error}</Message>
          <div className="mt-5 flex flex-wrap gap-3">
            <Button primary type="submit">{student ? "Save and continue" : "Create profile"}</Button>
            {!student && <Button onClick={() => setForm(demo())}>Use the demo student</Button>}
          </div>
        </form>
      </Card>
    </>
  );
}
