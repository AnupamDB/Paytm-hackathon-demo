const ROLES = [
  ["AI reads", "bg-brand-pale text-brand", "Your university invoice and sample documents.", "It copies what is printed. It never works out a figure."],
  ["Code calculates", "bg-ok-pale text-ok", "The rupee cost, GST, TCS and your yearly limit.", "Exact decimal maths, checked against hand-worked figures in tests."],
  ["Bank decides", "bg-sun/40 text-ink", "KYC, FEMA checks and the remittance itself.", "We prepare the file. An authorised bank approves and sends."],
];
const CHAIN = [["Student or parent", "Uploads the invoice"], ["EduForex AI, inside Paytm", "Prepares and explains"], ["Authorised Dealer Cat-I bank", "Verifies and sends"], ["Overseas university", "Receives the fee"]];

function Aarav() {
  return (
    <div className="rounded-2xl bg-white p-5 text-ink shadow-2xl sm:p-6">
      <p className="text-sm text-soft">Meet the student in our demo</p>
      <h2 className="text-2xl font-bold tracking-tight">Aarav Sharma</h2>
      <p className="text-soft">Pune. Admitted to Example University, United States.</p>
      <div className="relative mx-auto my-3 h-[110px] w-[280px] max-w-full overflow-hidden" aria-hidden="true">
        <svg viewBox="0 0 280 110" className="absolute inset-0 size-full">
          <path d="M10 78 Q140 -35 270 78" fill="none" stroke="#1746d1" strokeOpacity=".35" strokeWidth="2.5" strokeDasharray="2 7" strokeLinecap="round" />
          <circle cx="10" cy="78" r="6" fill="#1746d1" /><circle cx="270" cy="78" r="6" fill="#1746d1" />
        </svg>
        <span className="plane absolute top-0 left-0 -mt-2 -ml-2 size-4 rounded-full bg-sun ring-4 ring-brand/30" />
        <span className="absolute bottom-0 left-0 text-sm font-semibold">Pune</span>
        <span className="absolute right-0 bottom-0 text-sm font-semibold">US</span>
      </div>
      <dl className="grid grid-cols-3 gap-3 border-t border-line pt-4">
        {[["Invoice", "USD 15,000"], ["Due in", "20 days"], ["Paid by", "Parent"]].map(([k, v]) => (
          <div key={k}><dt className="text-sm text-soft">{k}</dt><dd className="font-semibold">{v}</dd></div>
        ))}
      </dl>
    </div>
  );
}

export default function Hero({ start, busy, error, status }) {
  return (
    <>
      <div className="bg-brand bg-[radial-gradient(50rem_26rem_at_90%_0%,rgb(255_255_255/0.18),transparent)] text-white">
        <div className="mx-auto grid max-w-[1120px] items-center gap-10 px-4 py-10 sm:px-6 sm:py-16 lg:grid-cols-[1.15fr_1fr]">
          <div>
            <p className="mb-3 font-semibold text-sun">Overseas education payments, made clear</p>
            <h1 className="text-4xl leading-[1.05] font-bold tracking-tight text-balance sm:text-6xl">From admission letter to payment-ready.</h1>
            <p className="mt-5 max-w-xl text-lg leading-snug text-white/90 sm:text-xl">
              Upload the university invoice. We read it, show what it really costs in rupees, check your documents and plan the payment.
              Then a regulated bank makes the final decision.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <button disabled={busy} onClick={start} className="min-h-14 rounded-lg bg-sun px-7 text-lg font-bold text-ink hover:bg-white disabled:opacity-60">
                {busy ? "Getting ready…" : "Start Aarav’s journey"}
              </button>
              <a href="#profile" className="grid min-h-14 place-items-center rounded-lg border-2 border-white/70 px-6 text-lg font-semibold hover:bg-white hover:text-brand">Use my own details</a>
            </div>
            {status && !status.ai && (
              <p role="status" className="mt-4 max-w-xl rounded-lg bg-white/15 px-4 py-3">
                The AI service is not available right now{status.problem ? `. ${status.problem}` : " because no API key is set"}. The demo still works, using simple rules instead.
              </p>
            )}
            {error && <p role="status" className="mt-4 max-w-xl rounded-lg bg-bad-pale px-4 py-3 text-ink">{error}</p>}
            <p className="mt-4 text-[15px] text-white/80">About three minutes. All people and documents in the demo are fictional. Nothing is ever sent.</p>
          </div>
          <Aarav />
        </div>
      </div>

      <div className="mx-auto max-w-[1120px] px-4 sm:px-6">
        <dl className="grid gap-6 border-b border-line py-10 sm:grid-cols-3">
          {[["12.54 lakh", "Indian students enrolled in universities and tertiary institutions abroad, January 2025", "Ministry of External Affairs"],
            ["US$2.92B", "Sent abroad for studies under the Liberalised Remittance Scheme in FY 2024–25", "RBI Bulletin"],
            ["₹0", "Held or sent by EduForex AI. An authorised bank executes every real remittance", "Our design rule"]].map(([n, what, src]) => (
            <div key={n}>
              <dt className="text-4xl font-bold tracking-tight text-brand sm:text-5xl">{n}</dt>
              <dd className="mt-1 text-lg leading-snug">{what}</dd>
              <dd className="mt-1 text-sm text-soft">{src}</dd>
            </div>
          ))}
        </dl>

        <section className="py-10">
          <h2 className="text-3xl font-bold tracking-tight">Who does what</h2>
          <p className="mt-1 max-w-2xl text-lg text-soft">Every step is labelled, so you always know whether the AI, fixed code or the bank is responsible.</p>
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            {ROLES.map(([name, tone, what, how]) => (
              <div key={name} className="rounded-xl border border-line p-5">
                <span className={`rounded-full px-3 py-0.5 text-sm font-semibold ${tone}`}>{name}</span>
                <p className="mt-3 text-lg leading-snug font-semibold">{what}</p>
                <p className="mt-1 text-soft">{how}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="border-t border-line py-10">
          <h2 className="text-3xl font-bold tracking-tight">The partner model we propose</h2>
          <ol className="mt-6 grid gap-3 md:grid-cols-4">
            {CHAIN.map(([who, does], i) => (
              <li key={who} className={`relative rounded-xl p-4 ${i === 1 ? "bg-brand text-white" : "bg-page"}`}>
                <span className={`text-sm ${i === 1 ? "text-white/80" : "text-soft"}`}>Step {i + 1}</span>
                <p className="text-lg leading-tight font-semibold">{who}</p>
                <p className={i === 1 ? "text-white/90" : "text-soft"}>{does}</p>
              </li>
            ))}
          </ol>
          <p className="mt-3 text-[15px] text-soft">A proposal for discussion. It is not an approved arrangement with any bank, and the demo simulates every partner.</p>
        </section>
      </div>
    </>
  );
}
