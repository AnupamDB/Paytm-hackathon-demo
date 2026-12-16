import { useEffect, useRef, useState } from "react";
import { change, hasToken, request, setToken } from "./api";
import Assistant from "./Assistant";
import Route from "./Route";
import Documents from "./steps/Documents";
import Forex from "./steps/Forex";
import Invoice from "./steps/Invoice";
import Payment from "./steps/Payment";
import Plan from "./steps/Plan";
import Profile from "./steps/Profile";
import { Message } from "./ui";

const STEPS = ["Profile", "Invoice", "Cost", "Documents", "Plan", "Payment"];

export default function App() {
  const [journey, setJourney] = useState(null);
  const [step, setStep] = useState(0);
  const [status, setStatus] = useState(null);
  const [preview, setPreview] = useState(null);
  const [language, setLanguage] = useState("English");
  const [loading, setLoading] = useState(hasToken());
  const [error, setError] = useState("");
  const [asking, setAsking] = useState(false);

  const { invoice, plan, payment } = journey ?? {};
  const done = [!!journey, !!plan, !!plan?.chosen, !!plan && plan.status !== "fix" && !plan.checklist.some((d) => !d.ready),
    plan?.status === "ready", payment?.status === "completed"];

  useEffect(() => {
    request("GET", "/api/status").then((r) => r.json()).then(setStatus).catch(() => {});
    if (!hasToken()) return;
    request("GET", "/api/students/me").then((r) => r.json()).then((j) => {
      setJourney(j);
      setStep(j.payment ? 5 : j.plan ? 4 : 1);
    }).catch((e) => (e.status === 401 ? setToken(null) : setError(e.message))).finally(() => setLoading(false));
  }, []);

  const go = (n) => { setStep(n); window.scrollTo(0, 0); };
  const shown = useRef(step);
  useEffect(() => {  // move keyboard and screen-reader users to the new step
    if (shown.current !== step) document.querySelector("main h1")?.focus({ preventScroll: true });
    shown.current = step;
  }, [step]);

  async function saveProfile(profile) {
    if (journey) return setJourney(await change("PUT", "/api/students/me", profile));
    const r = await change("POST", "/api/students", profile);
    setToken(r.token);
    setJourney(r.journey);
  }
  async function deleteAll() {
    if (!confirm("Delete your profile, invoices and simulated payments from this server?")) return;
    try {
      await change("DELETE", "/api/students/me");
      setToken(null);
      setJourney(null);
      setPreview(null);
      go(0);
    } catch (e) { setError(e.message); }
  }

  const common = { journey, setJourney, next: () => go(step + 1), back: () => go(step - 1) };
  const screens = [
    () => <Profile key={journey ? "edit" : "new"} student={journey?.student} save={saveProfile} next={common.next} />,
    () => <Invoice {...common} status={status} preview={preview} setPreview={setPreview} />,
    () => <Forex {...common} />,
    () => <Documents key={invoice.id} {...common} status={status} goToPayment={() => go(5)} />,
    () => <Plan {...common} language={language} />,
    () => <Payment key={invoice.id} {...common} />,
  ];

  return (
    <div className={asking ? "lg:pr-[400px]" : ""}>
      <header className="sticky top-0 z-20 bg-brand-dark text-white">
        <div className="mx-auto flex h-16 max-w-[1120px] items-center gap-3 px-4 sm:px-6">
          <strong className="text-xl tracking-tight">EduForex AI</strong>
          {journey && (
            <div className="ml-auto flex items-center gap-2 sm:gap-3">
              <select aria-label="Language for AI answers" value={language} onChange={(e) => setLanguage(e.target.value)}
                className="h-11 rounded-lg border border-white/50 bg-brand-dark px-2">
                <option>English</option><option>Hindi</option><option>Hinglish</option>
              </select>
              <button aria-expanded={asking} onClick={() => setAsking(!asking)} className="h-11 rounded-lg bg-white px-4 font-semibold text-brand hover:bg-brand-pale">
                Ask<span className="max-sm:hidden"> a question</span>
              </button>
            </div>
          )}
        </div>
      </header>
      <Route journey={journey} steps={STEPS} step={step} done={done} go={go} />
      <main className="@container mx-auto min-h-[50vh] max-w-[1120px] px-4 sm:px-6">
        <Message tone="bad">{error}</Message>
        {!loading && !error && (step < 2 || plan ? screens[step]() : screens[1]())}
      </main>
      <footer className="border-t border-line bg-page">
        <div className="mx-auto flex max-w-[1120px] flex-wrap justify-between gap-x-6 gap-y-2 px-4 py-5 text-[15px] text-soft sm:px-6">
          <p>EduForex AI plans your payment. It never holds or sends money.</p>
          {journey && <button className="text-brand underline" onClick={deleteAll}>Delete my data</button>}
        </div>
      </footer>
      {journey && <Assistant language={language} open={asking} close={() => setAsking(false)} />}
    </div>
  );
}
