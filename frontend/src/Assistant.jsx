import { useEffect, useRef, useState } from "react";
import { ask, warning } from "./Explain";
import { Button } from "./ui";

const IDEAS = ["Why is TCS charged, and do I get it back?", "What should I do next?", "How do I check the invoice is not fake?"];

export default function Assistant({ language, setLanguage }) {
  const [turns, setTurns] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const box = useRef(null);
  useEffect(() => { box.current.scrollTop = box.current.scrollHeight; }, [turns, busy]);

  async function send(question) {
    question = question.trim();
    if (!question || busy) return;
    setText("");
    setBusy(true);
    const history = turns.filter((t) => !t.failed).slice(-6).map(({ role, content }) => ({ role, content: content.slice(0, 6000) }));
    const asked = [...turns, { role: "user", content: question }];
    setTurns(asked);
    try {
      const r = await ask({ question, history, language });
      setTurns([...asked, { role: "assistant", content: r.answer, note: warning(r) }]);
    } catch (e) {
      setTurns([...asked, { role: "assistant", content: e.message, failed: true }]);
    }
    setBusy(false);
  }

  return (
    <aside aria-label="Assistant" className="flex flex-col rounded-lg border border-line bg-white p-4 xl:sticky xl:top-5 xl:max-h-[calc(100vh-40px)]">
      <div className="mb-3 flex items-start justify-between gap-2">
        <h2 className="text-lg font-semibold">Ask a question</h2>
        <select aria-label="Answer language" value={language} onChange={(e) => setLanguage(e.target.value)} className="rounded-md border border-edge bg-white px-2 py-1 text-sm">
          <option>English</option><option>Hindi</option><option>Hinglish</option>
        </select>
      </div>
      <div ref={box} aria-live="polite" className="max-h-96 space-y-2 overflow-y-auto xl:max-h-none">
        {turns.map((t, i) => (
          <p key={i} className={`rounded-lg px-3 py-2 text-[15px] whitespace-pre-wrap wrap-anywhere ${t.role === "user" ? "ml-8 bg-brand text-white" : "bg-page"}`}>
            {t.content}{t.note && <span className="mt-1 block text-sm text-warn">{t.note}</span>}
          </p>
        ))}
        {busy && <p className="rounded-lg bg-page px-3 py-2">Thinking…</p>}
      </div>
      {!turns.length && <div className="grid gap-1.5">{IDEAS.map((q) => <Button key={q} className="px-3! py-1.5! text-sm" onClick={() => send(q)}>{q}</Button>)}</div>}
      <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); send(text); }}>
        <input aria-label="Question" maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Type a question"
          className="min-w-0 flex-1 rounded-md border border-edge px-3 py-2" />
        <Button primary type="submit" disabled={busy}>Ask</Button>
      </form>
    </aside>
  );
}
