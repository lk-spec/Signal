"use client";
import { useState, useEffect, FormEvent, ReactNode } from "react";
import {
  AudioLines,
  LayoutDashboard,
  Search,
  FolderKanban,
  FlaskConical,
  Plug,
  LogOut,
  Plus,
  ArrowUpRight,
  Download,
  Upload,
  ArrowRight,
  X,
} from "lucide-react";
type Space = { name: string; id: number };
type Row = {
  id: number;
  body: string;
  source: string;
  segment: string;
  topic: string;
  day: string;
  sentiment: string;
  keyword?: number;
  semantic?: number;
  mentions?: number;
};
type Topic = {
  topic: string;
  count: number;
  title: string;
  score: number;
  metric: string;
  proposal: string;
  negative: number;
};
type Decision = {
  id: number;
  title: string;
  stage: string;
  revision: number;
  refs: string;
};
type Version = {
  revision: number;
  body: string;
  stage: string;
  created: string;
};
type Data = { reports: Row[]; topics: Topic[]; decisions: Decision[] };
type Test = {
  mode: string;
  top: number;
  recall: number;
  abstain: number;
  ms: number;
  cases: { q: string; expected: number[]; got: number[] }[];
};
type Results = {
  summary: string | null;
  ms: number;
  hits: Row[];
  fallback: boolean;
};
const empty: Data = { reports: [], topics: [], decisions: [] };
const tabs = ["Overview", "Evidence", "Roadmap", "Evaluation", "Sources"];
const icons = [LayoutDashboard, Search, FolderKanban, FlaskConical, Plug];
const pct = (v: number) => Math.round(v * 1000) / 10 + "%";
const capital = (v: string) => v.charAt(0).toUpperCase() + v.slice(1);
async function api(path: string, body?: unknown, method = "POST") {
  const r = await fetch(
    "/api/" + path,
    body === undefined
      ? { cache: "no-store" }
      : {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  const data = await r.json();
  if (!r.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : data.detail?.[0]?.msg || "Request failed",
    );
  return data;
}
function Rows({ items }: { items: Row[] }) {
  return (
    <div>
      {!items.length && <p>No matching reports.</p>}
      {items.map((r) => (
        <div className="quote" key={r.id}>
          <div>
            <b>
              #{r.id} · {r.source}
            </b>{" "}
            · {r.segment} · {r.day}{" "}
            <span className={r.sentiment}>{r.sentiment}</span>
          </div>
          <p>{r.body}</p>
          {r.semantic !== undefined && (
            <small>
              {r.mentions} mentions · Neural cosine {r.semantic.toFixed(3)} ·
              Keyword cosine {r.keyword?.toFixed(3)}
            </small>
          )}
        </div>
      ))}
    </div>
  );
}
function Trend({ rows }: { rows: Row[] }) {
  const end = Math.max(...rows.map((r) => Date.parse(r.day)), 0);
  const bins = Array.from({ length: 8 }, (_, i) =>
    rows.filter(
      (r) => Math.floor((end - Date.parse(r.day)) / 604800000) === 7 - i,
    ),
  );
  const max = Math.max(1, ...bins.map((b) => b.length));
  const x = (i: number) => 44 + i * 68;
  const path = (bad: boolean) =>
    bins
      .map(
        (b, i) =>
          (i ? "L" : "M") +
          x(i) +
          " " +
          (162 -
            (145 *
              (bad
                ? b.filter((r) => r.sentiment === "Negative").length
                : b.length)) /
              max),
      )
      .join(" ");
  return (
    <section>
      <h3>Feedback volume</h3>
      <div className="legend">
        ● All reports　 <b>● Negative</b>
      </div>
      <svg
        viewBox="0 0 546 200"
        role="img"
        aria-label="Feedback per week for the last eight weeks of the dataset"
      >
        <defs>
          <linearGradient id="shade" x2="0" y2="1">
            <stop stopColor="#15af89" stopOpacity=".24" />
            <stop offset="100%" stopColor="#15af89" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <path d={"M44 " + (162 - 145 * f) + " H520"} stroke="#e1e6e2" />
            <text x="5" y={166 - 145 * f}>
              {Math.round(f * max * 10) / 10}
            </text>
          </g>
        ))}
        <path d={path(false) + " L520 162 H44Z"} fill="url(#shade)" />
        {[false, true].map((b) => (
          <path
            key={String(b)}
            d={path(b)}
            stroke={b ? "#e28653" : "#09866f"}
            fill="none"
            strokeWidth="3"
          />
        ))}
        {bins.map((b, i) => (
          <g key={i}>
            <circle
              cx={x(i)}
              cy={162 - (145 * b.length) / max}
              r="4"
              stroke="#09866f"
              strokeWidth="2"
              fill="white"
            >
              <title>{b.length} reports</title>
            </circle>
            <text x={x(i)} y="189" textAnchor="middle">
              {new Date(end - (7 - i) * 604800000).toISOString().slice(5, 10)}
            </text>
          </g>
        ))}
      </svg>
      <small>Weekly totals · dates mark week endings</small>
    </section>
  );
}
function Mix({ rows }: { rows: Row[] }) {
  let offset = 0;
  const bands = ["Negative", "Neutral", "Positive"].map((s, i) => {
    let n = rows.filter((r) => r.sentiment === s).length,
      f = n / Math.max(1, rows.length),
      start = offset;
    offset += f;
    return { s, n, f, start, color: ["#ed9867", "#d2dbd8", "#178f78"][i] };
  });
  return (
    <section>
      <h3>Sentiment mix</h3>
      <p>Based on keyword rules</p>
      <div className="mix">
        <div
          className="ring"
          style={{
            background: rows.length
              ? "conic-gradient(" +
                bands
                  .map(
                    (b) =>
                      b.color +
                      " " +
                      b.start * 100 +
                      "% " +
                      (b.start + b.f) * 100 +
                      "%",
                  )
                  .join(",") +
                ")"
              : "#eee",
          }}
        >
          <strong>{rows.length}</strong>
        </div>
        <div>
          {bands.map((b) => (
            <p key={b.s}>
              <i style={{ background: b.color }} />
              {b.s}　<b>{pct(b.f)}</b>
            </p>
          ))}
        </div>
      </div>
    </section>
  );
}
export default function Studio() {
  const [user, U] = useState(""),
    [spaces, S] = useState<Space[]>([]),
    [wid, W] = useState(0),
    [data, D] = useState<Data>(empty),
    [page, P] = useState(0),
    [busy, B] = useState(false),
    [msg, M] = useState(""),
    [register, R] = useState(true);
  const [seg, G] = useState("All segments"),
    [topic, T] = useState<Topic | null>(null),
    [tests, E] = useState<
      Record<string, { documents: string[]; scores: Test[] }>
    >({}),
    [suite, setSuite] = useState("challenge"),
    [hits, H] = useState<Results | null>(null),
    [file, F] = useState<File>(),
    [kind, K] = useState("csv"),
    [llm, L] = useState(false);
  const [decision, A] = useState<Decision | null>(null),
    [versions, V] = useState<Version[]>([]),
    [body, J] = useState(""),
    [stage, Y] = useState("Planned"),
    [selection, N] = useState(0);
  const [clusters, C] = useState<
    | { title: string; ids: number[]; unique: number; silhouette: number }[]
    | null
  >(null);
  const root = "w/" + wid;
  async function work(fn: () => Promise<void>) {
    B(true);
    M("");
    try {
      await fn();
    } catch (e) {
      M((e as Error).message);
    } finally {
      B(false);
    }
  }
  async function open(id: number) {
    let d = await api("w/" + id);
    W(id);
    D(d);
    C(null);
    P(0);
    G("All segments");
    H(null);
    A(null);
    T(null);
    V([]);
    J("");
    F(undefined);
  }
  async function init(last?: number) {
    const x = await api("spaces");
    S(x.spaces);
    await open(last || x.spaces[0].id);
    U(x.user);
    E(await api("benchmark"));
  }
  useEffect(() => {
    init().catch(() => {});
  }, []);
  function enter(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.currentTarget));
    work(async () => {
      await api("account/" + (register ? "register" : "login"), d);
      await init();
    });
  }
  function load(kind: string, live = false) {
    work(async () => {
      if (!live && kind !== "demo" && !file) throw Error("Select a file");
      const x = await api(root + "/import", {
        kind,
        live,
        raw: live || kind === "demo" ? "" : await file?.text(),
      });
      await open(wid);
      M(
        x.added +
          " new reports · " +
          (x.received - x.added) +
          " duplicates skipped",
      );
    });
  }
  function lookup(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    let values = Object.fromEntries(new FormData(e.currentTarget));
    H(null);
    work(async () =>
      H(await api(root + "/search", { ...values, generate: llm })),
    );
  }
  async function edit(d: Decision) {
    const v = await api(root + "/decisions/" + d.id);
    V(v);
    N(0);
    J(v[0].body);
    Y(v[0].stage);
    A(d);
  }
  function save(t: Topic) {
    work(async () => {
      const response = await api(root + "/decisions", {
        title: t.title,
        ids: data.reports
          .filter((r) => r.topic === t.topic)
          .slice(0, 500)
          .map((r) => r.id),
        generate: llm,
      });
      const fresh = await api(root);
      D(fresh);
      T(null);
      P(2);
      await edit(fresh.decisions.find((d: Decision) => d.id === response.id));
      if (response.fallback)
        M("Model unavailable or citation check failed. Showing the template.");
    });
  }
  function revise() {
    work(async () => {
      await api(
        root + "/decisions/" + decision!.id,
        { stage, body, revision: versions[0].revision },
        "PUT",
      );
      D(await api(root));
      await edit(decision!);
      M("New version saved");
    });
  }
  function download() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([body], { type: "text/plain" }));
    a.download = "Signal-PRD-" + decision?.id + ".txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  }
  const logo = (
    <h2>
      <AudioLines size={28} /> Signal
    </h2>
  );
  const notice = (msg || busy) && (
    <div role="status" className="notice">
      {busy ? "Working…" : msg}
      <button onClick={() => M("")} aria-label="Dismiss">
        <X size={16} />
      </button>
    </div>
  );
  if (!user)
    return (
      <main className="login">
        <form onSubmit={enter}>
          {logo}
          <h1>{register ? "Create a local account" : "Welcome back"}</h1>
          <p>Turn customer reports into product decisions.</p>
          <label>
            Username
            <input
              required
              minLength={3}
              pattern="[A-Za-z0-9_\-]+"
              name="login"
              placeholder="Your local username"
            />
          </label>
          <label>
            Password
            <input
              name="password"
              required
              minLength={10}
              type="password"
              placeholder="At least 10 characters"
            />
          </label>
          <button className="primary" disabled={busy}>
            {register ? "Create account" : "Sign in"}
            <ArrowRight size={16} />
          </button>
          <button type="button" onClick={() => R(!register)}>
            {register ? "Sign in instead" : "Create a new account"}
          </button>
          {notice}
        </form>
      </main>
    );
  const rows = data.reports.filter(
    (r) => seg === "All segments" || r.segment === seg,
  );
  const toggle = (
    <label className="inline">
      <input
        type="checkbox"
        checked={llm}
        onChange={(e) => L(e.target.checked)}
      />
      Use local Ollama for drafts and answers
    </label>
  );
  return (
    <>
      <aside>
        {logo}
        <select
          aria-label="Workspace"
          value={wid}
          disabled={busy}
          onChange={(e) => work(() => open(+e.target.value))}
        >
          {spaces.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
        <button
          onClick={() => {
            let name = prompt("Workspace name");
            if (name)
              work(async () => {
                const x = await api("spaces", { name });
                await init(x.id);
              });
          }}
        >
          <Plus size={16} />
          New workspace
        </button>
        <nav>
          {tabs.map((t, i) => {
            const Icon = icons[i];
            return (
              <button
                key={t}
                className={page === i ? "active" : ""}
                onClick={() => {
                  P(i);
                  M("");
                  A(null);
                  T(null);
                }}
              >
                <Icon size={18} />
                {t}
              </button>
            );
          })}
        </nav>
        <footer>
          <small>LOCAL ACCOUNT</small>
          <button
            onClick={() =>
              work(async () => {
                await api("logout", {});
                location.reload();
              })
            }
          >
            <LogOut size={16} />
            {user} · Sign out
          </button>
        </footer>
      </aside>
      <main>
        <header>
          <div>
            <small>
              PRODUCT RESEARCH　 /　{spaces.find((s) => s.id === wid)?.name}
            </small>
            <h1>{tabs[page]}</h1>
          </div>
          <button className="primary" onClick={() => P(4)}>
            <Upload size={16} />
            Import feedback
          </button>
        </header>
        {notice}
        {page === 0 &&
          (!data.reports.length ? (
            <section>
              <h3>Start with customer feedback</h3>
              <p>
                Explore eight weeks of synthetic feedback, or import an export
                from your team.
              </p>
              <button
                disabled={busy}
                className="primary"
                onClick={() => load("demo")}
              >
                Load demo data <ArrowRight size={16} />
              </button>
            </section>
          ) : (
            <>
              <div className="stats">
                {[
                  ["Reports", data.reports.length],
                  [
                    "Negative signals",
                    data.reports.filter((r) => r.sentiment === "Negative")
                      .length,
                  ],
                  ["Sources", new Set(data.reports.map((r) => r.source)).size],
                  ["Decisions", data.decisions.length],
                ].map(([l, n]) => (
                  <section key={l}>
                    <small>{l}</small>
                    <strong>{n}</strong>
                  </section>
                ))}
              </div>
              <div className="line">
                <h3>Feedback trends</h3>
                <select
                  aria-label="Trend segment"
                  value={seg}
                  onChange={(e) => G(e.target.value)}
                >
                  {[
                    "All segments",
                    ...new Set(data.reports.map((r) => r.segment)),
                  ].map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div className="split">
                <Trend rows={rows} />
                <Mix rows={rows} />
              </div>
              <section>
                <h3>Prioritized opportunities</h3>
                <p>All segments · 45% share of reports + 55% negative rate</p>
                {data.topics.map((t) => (
                  <button className="topic" key={t.topic} onClick={() => T(t)}>
                    <b>{t.title}</b>
                    <span>{t.count} reports</span>
                    <span className="bar">
                      <i style={{ width: t.score + "%" }} />
                    </span>
                    <b>{t.score}</b>
                    <ArrowUpRight size={17} />
                  </button>
                ))}
              </section>
              <section>
                <div className="line">
                  <h3>Emerging themes</h3>
                  <button
                    disabled={busy}
                    onClick={() =>
                      work(async () => C(await api(root + "/clusters")))
                    }
                  >
                    Discover clusters
                  </button>
                </div>
                <p>
                  Group distinct comments by embedding similarity, independent
                  of predefined topics.
                </p>
                {clusters &&
                  (!clusters.length ? (
                    <p>Add at least four distinct, descriptive comments.</p>
                  ) : (
                    <>
                      <small>
                        Cosine silhouette {clusters[0].silhouette} · 1 indicates
                        better separation
                      </small>
                      {clusters.map((c, i) => (
                        <details key={i}>
                          <summary>
                            {c.title} · {c.unique} distinct comments ·{" "}
                            {c.ids.length} reports
                          </summary>
                          <Rows
                            items={data.reports.filter((r) =>
                              c.ids.includes(r.id),
                            )}
                          />
                        </details>
                      ))}
                    </>
                  ))}
              </section>
              {topic && (
                <div className="veil">
                  <section className="drawer">
                    <button onClick={() => T(null)}>
                      <X size={16} />
                      Close
                    </button>
                    <h2>{topic.title}</h2>
                    <p>{topic.proposal}</p>
                    <p>Measure {topic.metric}.</p>
                    {toggle}
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() => save(topic)}
                    >
                      Draft PRD
                    </button>
                    <p>Uses up to 500 most recent matching reports.</p>
                    {notice}
                    <Rows
                      items={data.reports
                        .filter((r) => r.topic === topic.topic)
                        .slice(0, 500)}
                    />
                  </section>
                </div>
              )}
            </>
          ))}
        {page === 1 && (
          <section>
            <h3>Ask Signal</h3>
            <p>
              Compare exact terms with semantic matches. Scores are
              similarities, not probabilities.
            </p>
            <form onSubmit={lookup} className="line">
              <input
                name="q"
                required
                placeholder="Why are receipts unavailable?"
              />
              <select name="mode">
                <option value="neural">MiniLM</option>
                <option value="hybrid">Hybrid</option>
                <option value="keyword">Keyword</option>
              </select>
              <button className="primary">Search</button>
            </form>
            {toggle}
            {hits && (
              <>
                <p>
                  {hits.hits.length} matches · {hits.ms} ms retrieval
                </p>
                {hits.fallback && (
                  <p>
                    Generation unavailable or citations invalid. Showing
                    original reports.
                  </p>
                )}
                <pre>{hits.summary}</pre>
              </>
            )}
            <Rows items={hits ? hits.hits : data.reports} />
          </section>
        )}
        {page === 2 &&
          (!decision ? (
            <section>
              <h3>Product decisions</h3>
              <p>
                Select an opportunity on Overview to create an evidence-backed
                PRD.
              </p>
              {data.decisions.map((d) => (
                <button
                  className="topic"
                  key={d.id}
                  onClick={() => work(() => edit(d))}
                >
                  <b>{d.title}</b>
                  <span>{d.stage}</span>v{d.revision}
                  <ArrowRight size={16} />
                </button>
              ))}
            </section>
          ) : (
            <section>
              <button onClick={() => A(null)}>← All decisions</button>
              <h2>{decision.title}</h2>
              <div className="line">
                <select
                  aria-label="Version"
                  value={selection}
                  onChange={(e) => {
                    const i = +e.target.value;
                    N(i);
                    J(versions[i].body);
                    Y(versions[i].stage);
                  }}
                >
                  {versions.map((v, i) => (
                    <option key={i} value={i}>
                      v{v.revision} · {v.created.slice(0, 10)}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Status"
                  value={stage}
                  onChange={(e) => {
                    Y(e.target.value);
                    J(
                      body.replace(
                        /^Status: .*$/m,
                        "Status: " + e.target.value,
                      ),
                    );
                  }}
                >
                  {["Planned", "In progress", "Shipped"].map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
                <button onClick={download}>
                  <Download size={15} />
                  Export text
                </button>
                <button className="primary" disabled={busy} onClick={revise}>
                  Save new version
                </button>
              </div>
              <textarea
                aria-label="PRD"
                value={body}
                onChange={(e) => J(e.target.value)}
              />
              <p>Save edits before changing versions or leaving this view.</p>
              <details>
                <summary>Original evidence</summary>
                <Rows
                  items={data.reports.filter((r) =>
                    JSON.parse(decision.refs).includes(r.id),
                  )}
                />
              </details>
            </section>
          ))}
        {page === 3 && (
          <>
            <select
              aria-label="Benchmark"
              value={suite}
              onChange={(e) => setSuite(e.target.value)}
            >
              <option value="challenge">Paraphrase challenge</option>
              <option value="development">Development set</option>
            </select>
            <p>
              {suite === "challenge"
                ? "30 synthetic reports · 26 answerable questions · 8 unrelated questions"
                : "20 synthetic reports · 18 answerable questions · 4 unrelated questions"}
              <br />
              Scores from a local run. Expand an engine to inspect its matches
              and misses.
            </p>
            {tests[suite]?.scores.map((t) => (
              <section key={t.mode}>
                <h3>{capital(t.mode)}</h3>
                <p>
                  Recall@3　{pct(t.recall)}　 ·　Top 1　{pct(t.top)}　
                  ·　Abstention　{pct(t.abstain)}　 ·　{t.ms.toFixed(1)} ms mean
                </p>
                <details>
                  <summary>Review query results</summary>
                  {t.cases.map((c) => (
                    <div className="quote" key={c.q}>
                      {c.q}
                      <p>
                        Expected IDs {c.expected.join(", ") || "none"} ·
                        Returned {c.got.join(", ") || "none"}
                        {c.expected.some((id) => !c.got.includes(id)) ||
                        (!c.expected.length && c.got.length)
                          ? " · Check mismatch"
                          : ""}
                        {Array.from(new Set([...c.expected, ...c.got])).map(
                          (id) => (
                            <span
                              key={id}
                              style={{
                                display: "block",
                                background: "transparent",
                                margin: 0,
                              }}
                            >
                              #{id} {tests[suite].documents[id - 1]}
                            </span>
                          ),
                        )}
                      </p>
                    </div>
                  ))}
                </details>
              </section>
            ))}
          </>
        )}
        {page === 4 && (
          <section>
            <h3>Add reports</h3>
            <p>
              Choose a CSV or JSON array with text, source, segment and day
              (YYYY-MM-DD). Only text is required. Up to 500 records per upload.
            </p>
            <select
              aria-label="Format"
              value={kind}
              onChange={(e) => K(e.target.value)}
            >
              {["csv", "json", "slack", "jira", "zendesk"].map((k) => (
                <option key={k} value={k}>
                  {k.toUpperCase()}
                </option>
              ))}
            </select>
            <input
              type="file"
              accept=".csv,.json"
              onChange={(e) => F(e.target.files?.[0])}
            />
            <button
              disabled={busy}
              className="primary"
              onClick={() => load(kind)}
            >
              Import file
            </button>
            {["slack", "jira", "zendesk"].includes(kind) && (
              <p>
                <button onClick={() => load(kind, true)}>
                  Fetch first page
                </button>{" "}
                Requires server credentials for the configured owner. Read only.
              </p>
            )}
            <hr />
            <h3>Sample workspace data</h3>
            <p>
              Appends synthetic records to this workspace. For a separate demo,
              create a fresh workspace.
            </p>
            <button disabled={busy} onClick={() => load("demo")}>
              Load demo data
            </button>
          </section>
        )}
      </main>
    </>
  );
}
