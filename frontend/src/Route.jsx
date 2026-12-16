import { day, inr, num } from "./api";

const COUNTRY = new Intl.DisplayNames(["en"], { type: "region" });
const STATUS = { fix: "Problems to fix", pending: "Steps pending", ready: "Ready for your bank" };
const HEIGHT = 44; // how high the flight path rises, in pixels
const rise = (i, n) => 4 * HEIGHT * (i / (n - 1)) * (1 - i / (n - 1)); // the same parabola as the drawn curve

function daysLeft(date) {
  const n = Math.round((new Date(date + "T00:00") - new Date().setHours(0, 0, 0, 0)) / 864e5);
  return n < 0 ? "Deadline passed" : n === 0 ? "Due today" : `Due in ${n} ${n === 1 ? "day" : "days"}`;
}

function Place({ label, name, detail, end, compact }) {
  return (
    <div className={`min-w-0 @4xl:pb-1 ${compact ? "max-sm:hidden" : ""} ${end ? "text-right @4xl:col-start-3" : ""}`}>
      <p className="text-sm text-white/80">{label}</p>
      <p className="text-lg leading-tight font-semibold text-balance wrap-anywhere sm:text-xl">{name}</p>
      <p className="text-sm text-white/80">{detail}</p>
    </div>
  );
}

/** The payment drawn as a flight path. Its stops are the steps, so it is also the main navigation. */
export default function Route({ journey, steps, step, done, go }) {
  const { student, plan, payment } = journey ?? {};
  const n = steps.length;
  const figures = plan && [
    ["Invoice", `${plan.currency} ${num(plan.amount)}`],
    ["Money needed", plan.chosen ? inr(plan.chosen.cash_needed) : "Choose a provider"],
    [plan.due_date ? daysLeft(plan.due_date) : "Due", plan.due_date ? day(plan.due_date) : "No date yet"],
    ["Status", payment?.status === "completed" ? "Simulation complete" : STATUS[plan.status]],
  ];
  const curve = `M${50 / n} ${HEIGHT} Q50 ${-HEIGHT} ${100 - 50 / n} ${HEIGHT}`;

  return (
    <div className="@container bg-brand text-white">
      <div className="mx-auto max-w-[1120px] px-4 py-3 sm:px-6 sm:py-5">
        <div className="grid grid-cols-2 items-end gap-x-6 gap-y-5 @4xl:grid-cols-[180px_minmax(0,1fr)_180px]">
          <Place compact={!!plan} label="From" name={student ? student.city || "India" : "India"} detail={student?.name ?? "Your bank account"} />
          <Place compact={!!plan} end label="To" name={student?.university ?? "Your university"} detail={student ? COUNTRY.of(student.destination) : "Anywhere abroad"} />
          <nav aria-label="Steps" className="relative col-span-2 @4xl:col-span-1 @4xl:col-start-2 @4xl:row-start-1" style={{ paddingTop: HEIGHT }}>
            <svg aria-hidden="true" viewBox={`0 0 100 ${HEIGHT}`} preserveAspectRatio="none" className="absolute inset-x-0 w-full overflow-visible" style={{ top: 22, height: HEIGHT }}>
              <path d={curve} fill="none" stroke="#fff" strokeOpacity=".55" strokeWidth="2" strokeDasharray="2 7" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
              <path d={curve} fill="none" stroke="#ffc93c" strokeWidth="3" vectorEffect="non-scaling-stroke" style={{ clipPath: `inset(-10px ${100 - ((step + 0.5) / n) * 100}% -10px 0)` }} />
            </svg>
            <ol className="relative grid" style={{ gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))` }}>
              {steps.map((name, i) => {
                const now = i === step;
                const closed = journey ? i > 1 && !plan : i > 0;
                const dot = now ? "border-sun bg-sun text-ink" : closed ? "border-dashed border-white/45 bg-brand text-white/55"
                  : "border-white bg-white text-brand shadow-lg group-hover:border-sun group-hover:bg-sun group-hover:text-ink";
                const lift = closed || now ? "" : "group-hover:scale-110 group-active:scale-95 motion-safe:transition-transform";
                const chip = now ? "font-semibold" : closed ? "text-white/55" : "border border-white/60 bg-white/10 group-hover:border-white group-hover:bg-white group-hover:text-brand";
                const why = closed ? (journey ? "Confirm your invoice to open this step" : "Create your profile to open this step") : now ? undefined : `Go to ${name}`;
                return (
                  <li key={name} style={{ transform: `translateY(${-rise(i, n)}px)` }}>
                    <button disabled={closed} title={why} aria-current={now ? "step" : undefined} onClick={() => go(i)}
                      className="group flex w-full flex-col items-center gap-1 rounded-lg pb-1 disabled:cursor-not-allowed">
                      <span className={`grid size-11 place-items-center rounded-full border-2 font-semibold ${dot} ${lift}`}>
                        {done[i] && !now ? <span aria-hidden="true">✓</span> : i + 1}
                      </span>
                      <span className={`rounded-full px-2.5 py-0.5 text-[15px] leading-snug ${chip} ${now ? "" : "max-sm:sr-only"}`}>{name}{done[i] && <span className="sr-only"> (done)</span>}</span>
                    </button>
                  </li>
                );
              })}
            </ol>
            {journey && <p className="mt-1 text-center text-sm text-white/80">{plan ? "Select any step to open it" : "Confirm your invoice to unlock the later steps"}</p>}
          </nav>
        </div>
        {figures && (
          <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-2 border-t border-white/30 pt-3 @4xl:grid-cols-4">
            {figures.map(([label, value]) => (
              <div key={label}><dt className="text-sm text-white/80">{label}</dt><dd className="text-base leading-tight sm:text-lg font-semibold tabular-nums">{value}</dd></div>
            ))}
          </dl>
        )}
      </div>
    </div>
  );
}
