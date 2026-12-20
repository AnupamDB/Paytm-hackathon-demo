import { useEffect, useRef, useState } from "react";
import { ask, warning } from "./Explain";
import { Button } from "./ui";

const IDEAS = ["Why is TCS charged, and do I get it back?", "What should I do next?", "How do I check the invoice is not fake?"];

export default function Assistant({ language, open, close }) {
  const [turns, setTurns] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const box = useRef(null);
  const input = useRef(null);
  useEffect(() => { if (open) input.current.focus(); }, [open]);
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
      setTurns([...asked, { role: "assistant", content: r.answer, note: warning(r), tools: r.tools }]);
    } catch (e) {
      setTurns([...asked, { role: "assistant", content: e.message, failed: true }]);
    }
    setBusy(false);
  }

  return (
    <aside aria-label="Assistant" hidden={!open} onKeyDown={(e) => e.key === "Escape" && close()}
      className={`${open ? "flex" : "hidden"} fixed inset-y-0 right-0 z-30 w-full flex-col border-l border-line bg-white sm:w-[400px]`}>
      <div className="flex h-16 flex-none items-center justify-between border-b border-line px-5">
        <h2 className="text-xl font-semibold">Ask a question</h2>
        <Button small onClick={close}>Close</Button>
      </div>
      <div ref={box} aria-live="polite" className="min-h-0 flex-1 space-y-3 overflow-y-auto p-5">
        {!turns.length && (
          <>
            <p className="text-soft">Answers use your own plan, in {language}. Try one of these:</p>
            {IDEAS.map((q) => <Button key={q} className="w-full text-left" onClick={() => send(q)}>{q}</Button>)}
          </>
        )}
        {turns.map((t, i) => (
          <p key={i} className={`w-fit rounded-2xl px-4 py-2.5 whitespace-pre-wrap wrap-anywhere ${t.role === "user" ? "ml-auto max-w-[85%] bg-brand text-white" : "bg-page"}`}>
            {t.content}
            {t.tools?.map((c) => (
              <span key={c.tool} title={JSON.stringify(c.args)} className="mt-2 flex w-fit items-center gap-1.5 rounded-full border border-brand/30 bg-brand-pale px-2.5 py-0.5 text-xs font-semibold text-brand">
                <span aria-hidden className="size-1.5 rounded-full bg-brand" />Answered with the EduForex MCP tool <code>{c.tool}</code>
              </span>
            ))}
            {t.note && <span className="mt-1 block text-sm text-warn">{t.note}</span>}
          </p>
        ))}
        {busy && <p className="w-fit rounded-2xl bg-page px-4 py-2.5">Thinking…</p>}
      </div>
      <form className="flex flex-none gap-2 border-t border-line p-4" onSubmit={(e) => { e.preventDefault(); send(text); }}>
        <input ref={input} aria-label="Question" maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Type a question"
          className="h-12 min-w-0 flex-1 rounded-lg border border-edge px-3.5" />
        <Button primary type="submit" disabled={busy}>Ask</Button>
      </form>
    </aside>
  );
}
