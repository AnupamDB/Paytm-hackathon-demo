import { useEffect, useState } from "react";
import { change, hasToken, request, setToken } from "./api";
import Assistant from "./Assistant";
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

  const common = { journey, setJourney, next: () => go(step + 1) };
  const screens = [
    () => <Profile key={journey ? "edit" : "new"} student={journey?.student} save={saveProfile} next={common.next} />,
    () => <Invoice {...common} status={status} preview={preview} setPreview={setPreview} />,
    () => <Forex {...common} />,
    () => <Documents key={invoice.id} {...common} status={status} goToPayment={() => go(5)} />,
    () => <Plan {...common} language={language} />,
    () => <Payment key={invoice.id} {...common} />,
  ];

  return (
    <>
      <header className="flex flex-wrap items-baseline gap-x-5 gap-y-1 bg-brand px-5 py-3.5 text-white">
        <strong className="text-lg">EduForex AI</strong>
        <span>Plans your payment. Never holds or sends money.</span>
        {journey && <span className="ml-auto flex gap-4 text-sm">{journey.student.name}<button className="underline" onClick={deleteAll}>Delete my data</button></span>}
      </header>
      <div className={`mx-auto grid max-w-[1400px] items-start gap-5 p-3 sm:p-5 ${journey ? "lg:grid-cols-[170px_minmax(0,1fr)] xl:grid-cols-[170px_minmax(0,1fr)_320px]" : "max-w-4xl!"}`}>
        {journey && (
          <nav aria-label="Steps" className="lg:sticky lg:top-5">
            <ol className="grid grid-cols-3 gap-1 sm:grid-cols-6 lg:grid-cols-1">
              {STEPS.map((name, i) => (
                <li key={name}>
                  <button disabled={i > 1 && !plan} aria-current={i === step ? "step" : undefined} onClick={() => go(i)}
                    className={`w-full rounded-md px-3 py-2 text-left disabled:opacity-45 ${i === step ? "bg-white font-semibold shadow-sm" : "hover:bg-white/60"}`}>
                    <span aria-hidden="true" className={`mr-2 ${done[i] ? "text-brand" : "text-soft"}`}>{done[i] ? "✓" : i + 1}</span>{name}
                    {done[i] && <span className="sr-only"> (done)</span>}
                  </button>
                </li>
              ))}
            </ol>
          </nav>
        )}
        <main className="min-w-0">
          <Message tone="bad">{error}</Message>
          {!loading && !error && (step < 2 || plan ? screens[step]() : screens[1]())}
        </main>
        {journey && <div className="min-w-0 lg:col-start-2 xl:col-start-3 xl:row-start-1 xl:h-full"><Assistant language={language} setLanguage={setLanguage} /></div>}
      </div>
    </>
  );
}
