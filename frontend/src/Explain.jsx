import { useEffect, useState } from "react";
import { num, request } from "./api";
import { Button } from "./ui";

export const ask = async (body) => (await request("POST", "/api/ask", body)).json();
export const warning = (r) =>
  r.notice || (r.unverified.length ? `Not from the calculator, so do not rely on: ${r.unverified.map(num).join(", ")}` : "");

/** One button that asks the assistant a fixed question. The answer clears when the inputs (version) change. */
export default function Explain({ question, label, version }) {
  const [state, setState] = useState({});
  useEffect(() => setState({}), [version]);

  async function run() {
    setState({ busy: true });
    try {
      const r = await ask({ question });
      setState({ text: r.answer, note: warning(r) });
    } catch (e) { setState({ text: e.message }); }
  }
  return (
    <div className="mt-4">
      {state.text
        ? <p role="status" className="rounded-lg bg-page px-4 py-3 whitespace-pre-wrap">{state.text}<span className="mt-1 block text-sm text-warn">{state.note}</span></p>
        : <Button disabled={state.busy} onClick={run}>{state.busy ? "Thinking…" : label}</Button>}
    </div>
  );
}
