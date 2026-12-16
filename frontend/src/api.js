const KEY = "eduforex-token";
export const hasToken = () => Boolean(localStorage.getItem(KEY));
export const setToken = (t) => (t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY));

export async function request(method, path, body, headers = {}) {
  const isFile = body instanceof FormData;
  const token = localStorage.getItem(KEY);
  let r;
  try {
    r = await fetch(path, {
      method,
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
        ...(body && !isFile && { "Content-Type": "application/json" }),
        ...headers,
      },
      body: isFile ? body : body && JSON.stringify(body),
    });
  } catch {
    throw new Error("The EduForex AI server is not responding.");
  }
  if (!r.ok) {
    const { detail } = await r.json().catch(() => ({}));
    const field = Array.isArray(detail) ? String(detail[0].loc.at(-1)).replaceAll("_", " ") : "";
    const text = typeof detail === "string" ? detail : field ? `Check this field: ${field}.` : "Something went wrong. Try again.";
    throw Object.assign(new Error(text), { status: r.status });
  }
  return r;
}

// Changes run one after another, so quick clicks cannot overwrite each other.
let queue = Promise.resolve();
export function change(method, path, body, headers) {
  const run = queue.then(() => request(method, path, body, headers)).then((r) => (r.status === 204 ? null : r.json()));
  queue = run.catch(() => {});
  return run;
}

export async function download(path, name) {
  const url = URL.createObjectURL(await (await request("GET", path)).blob());
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const inr = (x) => "₹" + Number(x).toLocaleString("en-IN", { maximumFractionDigits: 0 });
export const num = (x) => Number(x).toLocaleString("en-US", { maximumFractionDigits: 2 });
export const day = (s) =>
  new Date(s + "T00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
