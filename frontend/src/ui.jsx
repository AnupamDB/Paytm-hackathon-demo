export const CURRENCIES = ["USD", "GBP", "EUR", "CAD", "AUD", "NZD", "SGD", "CHF", "SEK", "JPY"];

export function Button({ primary, className = "", ...props }) {
  const look = primary
    ? "border-brand bg-brand text-white hover:bg-brand-dark"
    : "border-edge bg-white hover:border-brand hover:bg-brand-pale";
  return <button type="button" {...props} className={`rounded-md border px-4 py-2 text-left disabled:opacity-50 ${look} ${className}`} />;
}

export function Card({ title, children }) {
  return (
    <section className="mb-5 rounded-lg border border-line bg-white p-4 sm:p-6">
      {title && <h2 className="mb-3 text-xl font-semibold">{title}</h2>}
      {children}
    </section>
  );
}

export function Heading({ title, children }) {
  return (
    <div className="mb-5">
      <h1 className="text-3xl font-semibold text-balance">{title}</h1>
      <p className="mt-1 text-soft">{children}</p>
    </div>
  );
}

const TONES = { good: "bg-brand-pale", warn: "bg-warn-pale", bad: "bg-bad-pale" };
export function Message({ tone = "good", children }) {
  return children ? <p role="status" className={`my-3 rounded-md px-4 py-3 ${TONES[tone]}`}>{children}</p> : null;
}

export function Field({ label, note, tone, children }) {
  return (
    <label className="block text-sm text-soft">
      {label}
      {children}
      {note && <span className={`mt-1 block text-[13px] ${tone === "found" ? "text-brand" : "text-warn"}`}>{note}</span>}
    </label>
  );
}

export const control = "mt-1 block w-full rounded-md border border-edge bg-white px-3 py-2 text-base text-ink";
export const grid = "grid items-start gap-4 sm:grid-cols-2 xl:grid-cols-3";
