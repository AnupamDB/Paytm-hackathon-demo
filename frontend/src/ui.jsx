export const CURRENCIES = ["USD", "GBP", "EUR", "CAD", "AUD", "NZD", "SGD", "CHF", "SEK", "JPY"];

export function Button({ primary, small, className = "", ...props }) {
  const look = primary
    ? "border-brand bg-brand text-white font-semibold enabled:hover:bg-brand-dark"
    : "border-edge bg-white enabled:hover:border-brand enabled:hover:bg-brand-pale";
  const size = small ? "min-h-10 px-3.5 text-[15px]" : "min-h-12 px-5";
  return <button type="button" {...props} className={`rounded-lg border py-1.5 disabled:opacity-50 ${size} ${look} ${className}`} />;
}

/** Title on the left and content on the right. With `wide`, the content uses the full width under the title. */
export function Section({ title, note, wide, children }) {
  return (
    <section className={`border-t border-line py-7 ${wide ? "" : "@4xl:grid @4xl:grid-cols-[210px_minmax(0,1fr)] @4xl:gap-10"}`}>
      {title && (
        <div className={`mb-4 ${wide ? "" : "@4xl:sticky @4xl:top-24 @4xl:self-start"}`}>
          <h2 className="text-xl leading-tight font-semibold text-balance">{title}</h2>
          {note && <p className="mt-1 text-[15px] text-soft">{note}</p>}
        </div>
      )}
      <div className="min-w-0">{children}</div>
    </section>
  );
}

const WHO = {
  ai: ["AI reads", "bg-brand-pale text-brand"], explain: ["AI explains", "bg-brand-pale text-brand"],
  calc: ["Code calculates", "bg-ok-pale text-ok"], check: ["Code checks", "bg-ok-pale text-ok"],
  you: ["You confirm", "bg-page text-ink"], bank: ["Bank decides", "bg-sun/40 text-ink"],
};
/** Small labels saying who is responsible for this step: the AI, fixed code, you or the bank. */
export function Who({ roles }) {
  return (
    <ul aria-label="Who does what on this step" className="mb-3 flex flex-wrap gap-2">
      {roles.map((r) => <li key={r} className={`rounded-full px-3 py-0.5 text-sm font-semibold ${WHO[r][1]}`}>{WHO[r][0]}</li>)}
    </ul>
  );
}

export function Heading({ title, children, aside, who }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 pt-6 pb-5 sm:pt-8 sm:pb-6">
      <div className="max-w-2xl">
        {who && <Who roles={who} />}
        <h1 tabIndex={-1} className="text-3xl leading-tight font-bold tracking-tight text-balance sm:text-4xl">{title}</h1>
        <p className="mt-2 text-lg leading-snug text-soft">{children}</p>
      </div>
      {aside}
    </div>
  );
}

/** Back and the main action, always in the same place at the bottom of the screen. */
export function Actions({ back, hint, children }) {
  return (
    <div className="full-bleed sticky bottom-0 z-10 mt-2 flex items-center gap-3 border-t border-line bg-white py-3">
      {back && <Button onClick={back}>Back</Button>}
      {hint && <p className="hidden min-w-0 text-[15px] text-soft @2xl:block">{hint}</p>}
      <div className="ml-auto flex gap-3">{children}</div>
    </div>
  );
}

const TONES = { good: "bg-ok-pale", info: "bg-brand-pale", warn: "bg-warn-pale", bad: "bg-bad-pale" };
export function Message({ tone = "good", children }) {
  return children ? <p role="status" className={`my-3 rounded-lg px-4 py-3 ${TONES[tone]}`}>{children}</p> : null;
}

export function Field({ label, note, tone, className = "", children }) {
  return (
    <label className={`block text-[15px] font-medium ${className}`}>
      {label}
      {children}
      {note && <span className={`mt-1 block text-sm font-normal ${tone === "found" ? "text-ok" : "text-warn"}`}>{note}</span>}
    </label>
  );
}

export const control = "mt-1.5 block h-12 w-full rounded-lg border border-edge bg-white px-3.5 text-base font-normal text-ink hover:border-brand disabled:bg-page disabled:hover:border-edge";
