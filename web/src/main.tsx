import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Library,
  Search,
  Columns2,
  TableProperties,
  Settings2,
  Activity,
  Plus,
  Moon,
  Sun,
  ArrowUp,
  FileText,
  BookOpen,
  ShieldCheck,
  Trash2,
  RefreshCcw,
  UploadCloud,
  X,
  FileSearch,
  Check,
  PanelRight,
  Layers,
  Download,
  LoaderCircle,
  FolderClosed,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./theme.css";
import { Evaluation } from "./Evaluation";
import {
  api,
  examples,
  download,
  title,
  type Space,
  type Doc,
  type Answer,
  type Row,
  type Passage,
  type Change,
} from "./api";

const pages = [
  ["Search", Search],
  ["Library", Library],
  ["Compare", Columns2],
  ["Extract", TableProperties],
  ["Activity", Activity],
  ["Models", Settings2],
] as const;
const heading = [
  "Find evidence",
  "Document library",
  "Compare versions",
  "Extract fields",
  "Workspace activity",
  "Model settings",
];
const desc = [
  "Search your documents and check every source.",
  "Organize files and review earlier versions.",
  "Review what changed between two sources.",
  "Collect exact values and trace them back to the source.",
  "Local library totals and recent search activity in this tab.",
  "Start offline. Connect a model only when you need it.",
];
const labels = [
  "Search evidence",
  "Library",
  "Compare",
  "Extract",
  "Activity",
  "Models",
];
const promptExamples = [
  "What is the meal allowance?",
  "When should I submit receipts?",
];
function Mark({ text, needle }: { text: string; needle: string }) {
  const start = text.toLowerCase().indexOf(needle.toLowerCase());
  return start < 0 || !needle ? (
    <>{text}</>
  ) : (
    <>
      {text.slice(0, start)}
      <mark>{text.slice(start, start + needle.length)}</mark>
      {text.slice(start + needle.length)}
    </>
  );
}
function quantity(n: number, noun: string, plural = noun + "s") {
  return n + " " + (n === 1 ? noun : plural);
}
function App() {
  const [page, go] = useState(0),
    [dark, theme] = useState(localStorage.getItem("folio-theme") === "night");
  const [ws, setWs] = useState("local"),
    [spaces, setSpaces] = useState<Space[]>([]),
    [docs, setDocs] = useState<Doc[]>([]);
  const [busy, work] = useState("Opening library"),
    [error, warn] = useState(""),
    [notice, tell] = useState("");
  const [query, ask] = useState(""),
    [limit, top] = useState(4),
    [scope, filter] = useState(""),
    [term, find] = useState("");
  const [history, log] = useState<Answer[]>([]),
    [answer, show] = useState<Answer>(),
    [context, follow] = useState(false);
  const [preview, read] = useState<Passage[]>([]),
    [selected, focus] = useState(0),
    [needle, highlight] = useState("");
  const [left, setLeft] = useState(""),
    [right, setRight] = useState(""),
    [changes, diff] = useState<Change[]>();
  const [doc, choose] = useState(""),
    [fields, extract] = useState<Row[]>(),
    [keys, configure] = useState("Owner");
  const [provider, setProvider] = useState("offline"),
    [model, select] = useState(""),
    [models, list] = useState<string[]>([]),
    [key, setKey] = useState(""),
    [embedding, embed] = useState(""),
    [consent, allow] = useState(false);
  const uploader = useRef<HTMLInputElement>(null),
    current = useRef<AbortController | null>(null),
    previewEl = useRef<HTMLElement>(null);
  const root = "spaces/" + ws,
    base = root + "/documents";
  const cloud = !["offline", "ollama"].includes(provider);
  const active = docs.filter((d) => d.active);
  const spaceName = spaces.find((s) => s.id === ws)?.name || "My library";
  const isSample = docs.some((d) => d.name === "Travel policy.md");
  function forget() {
    log([]);
    show(undefined);
    ask("");
    follow(false);
    allow(false);
  }
  function clear() {
    read([]);
    focus(0);
    highlight("");
    diff(undefined);
    extract(undefined);
    filter("");
    find("");
    forget();
  }
  async function run(msg: string, fn: (signal: AbortSignal) => Promise<void>) {
    if (current.current) return;
    const ctrl = new AbortController();
    current.current = ctrl;
    work(msg);
    warn("");
    tell("");
    try {
      await fn(ctrl.signal);
    } catch (e) {
      if (!ctrl.signal.aborted)
        warn(e instanceof Error ? e.message : "Please try again.");
    } finally {
      current.current = null;
      work("");
    }
  }
  async function load(id = ws) {
    const spaces = await api<Space[]>("spaces");
    const items = await api<Doc[]>("spaces/" + id + "/documents");
    setSpaces(spaces);
    if (ws !== id) {
      setKey("");
      select("");
      list([]);
      setProvider("offline");
      embed("");
      configure("Owner");
    }
    setWs(id);
    setDocs(items);
    clear();
    const newer = items.find((d) => d.version > 1) ?? items[0],
      older =
        items.find((d) => d.name === newer?.name && d.id !== newer.id) ??
        items.find((d) => d.id !== newer?.id);
    setLeft(older?.id || "");
    setRight(newer?.id || "");
    choose(newer?.id || "");
  }
  useEffect(() => {
    void run("Opening library", () => load());
  }, []);
  useEffect(() => {
    if (preview.length) {
      previewEl.current
        ?.querySelector(".focus")
        ?.scrollIntoView({ block: "nearest" });
      if (innerWidth < 970)
        previewEl.current?.scrollIntoView({ block: "start" });
    }
  }, [preview, selected]);
  function navigate(index: number) {
    if (busy) return;
    go(index);
    read([]);
    tell("");
    warn("");
    allow(false);
  }
  function switchSpace(id: string) {
    void run("Opening workspace", async () => {
      await load(id);
      go(0);
    });
  }
  function newSpace() {
    const name = window.prompt("Workspace name");
    if (name?.trim())
      void run("Creating workspace", async () => {
        const s = await api<Space>("spaces", "POST", { name });
        await load(s.id);
        go(0);
        allow(false);
      });
  }
  function upload(files: File[]) {
    if (!files.length) return;
    void run("Reading documents", async () => {
      let success = 0,
        dups = 0;
      const issues: string[] = [];
      for (const [i, file] of files.entries()) {
        work("Indexing " + (i + 1) + " of " + files.length + " · " + file.name);
        try {
          if (file.size > 8388608) throw new Error("Maximum 8 MiB per file.");
          const r = await api<{ duplicate: boolean; skipped: number[] }>(
            base + "?name=" + encodeURIComponent(file.name),
            "POST",
            file,
          );
          if (r.duplicate) dups++;
          else success++;
          if (r.skipped.length)
            issues.push(
              file.name + " · no text on pages " + r.skipped.join(", "),
            );
        } catch (e) {
          issues.push(file.name + " · " + (e as Error).message);
        }
      }
      await load();
      tell(
        success +
          " indexed" +
          (dups ? " · " + dups + " duplicate(s) skipped" : ""),
      );
      warn(issues.join(" / "));
    });
  }
  const sample = () =>
    upload(examples.map(([name, data]) => new File([data], name)));
  function view(id: string, passage = 0, quote = "") {
    void run("Opening source", async () => {
      const p = await api<Passage[]>(base + "/" + id);
      read(p);
      focus(passage || p[0].id);
      highlight(quote);
    });
  }
  function search(text = query) {
    if (!text.trim()) return;
    if (cloud && !consent) {
      warn("Confirm cloud sharing for this question.");
      return;
    }
    void run("Searching", async (signal) => {
      read([]);
      show(undefined);
      allow(false);
      const a = await api<Answer>(
        root + "/ask",
        "POST",
        {
          question: text,
          k: limit,
          doc: scope || null,
          provider,
          key,
          model,
          embedding,
          consent,
          follow_up: context ? history[0]?.query.slice(-200) || "" : "",
        },
        signal,
      );
      log((old) => [a, ...old].slice(0, 10));
      show(a);
      ask(text);
      follow(false);
    });
  }
  async function compare(a: string, b: string) {
    if (!a || !b || a === b) {
      diff(undefined);
      return;
    }
    diff(undefined);
    await run("Comparing", async () =>
      diff(await api<Change[]>(root + "/compare?left=" + a + "&right=" + b)),
    );
  }
  useEffect(() => {
    if (page === 2) void compare(left, right);
  }, [page, left, right]);
  function extractFields(fmt: "json" | "csv" = "json") {
    void run("Extracting", async () => {
      const body = {
        labels: keys
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean),
      };
      const path = base + "/" + doc + "/extract";
      if (fmt === "csv")
        download(
          "fields.csv",
          await api<Blob>(path + "?fmt=csv", "POST", body),
        );
      else extract(await api<Row[]>(path, "POST", body));
    });
  }
  const options = docs.map((d) => (
    <option key={d.id} value={d.id}>
      {title(d)}
      {d.active ? "" : " · archived"}
    </option>
  ));
  const addButton = (
    <button
      className="primary"
      disabled={!!busy}
      onClick={() => uploader.current?.click()}
    >
      <Plus size={17} /> Add documents
    </button>
  );
  const empty = (
    <div className="empty">
      <div className="papers">
        <FileText />
        <FileSearch />
      </div>
      <h2>Start with a document</h2>
      <p>
        Add a file or explore two versions of a sample travel policy. You can
        remove them from the library.
      </p>
      <div className="flex flex-wrap justify-center gap-3">
        {addButton}
        <button className="secondary" onClick={sample}>
          Try sample policies
        </button>
      </div>
      <small>PDF, TXT, MD, DOCX, CSV, XLSX and PPTX · 8 MiB each</small>
    </div>
  );
  const recent = (
    <div className="stack">
      {history.map((a, i) => (
        <button
          key={i}
          className="line"
          onClick={() => {
            navigate(0);
            ask(a.query);
            show(a);
          }}
        >
          <Search size={16} />
          <span className="truncate flex-1">{a.query}</span>
          <small>
            {quantity(a.sources.length, "source")} · {a.ms} ms
          </small>
        </button>
      ))}
    </div>
  );
  const source = (p: Passage, body: string = p.body) => (
    <button
      key={p.id}
      className="hit"
      onClick={() => view(p.doc, p.id, body !== p.body ? body : "")}
    >
      <span className="flex items-center gap-2">
        <span className="tag">{p.ref || "#" + p.position}</span>
        <b>{title(p)}</b>
        <small>{p.location}</small>
        <PanelRight size={15} className="ml-auto shrink-0" />
      </span>
      <span className="block excerpt">{body}</span>
    </button>
  );
  return (
    <main className={dark ? "night" : ""}>
      <input
        type="file"
        disabled={!!busy}
        multiple
        accept=".pdf,.docx,.txt,.md,.csv,.xlsx,.pptx"
        hidden
        ref={uploader}
        onChange={(e) => {
          upload(Array.from(e.target.files || []));
          e.target.value = "";
        }}
      />
      <aside>
        <div className="brand">
          <span>
            <Layers size={23} />
          </span>
          Folio
        </div>
        <div className="workspaces">
          <FolderClosed size={16} />
          <select
            disabled={!!busy}
            aria-label="Workspace"
            value={ws}
            onChange={(e) => switchSpace(e.target.value)}
          >
            {spaces.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
          <button
            disabled={!!busy}
            className="icon"
            aria-label="New workspace"
            title="New workspace"
            onClick={newSpace}
          >
            <Plus size={16} />
          </button>
        </div>
        <nav>
          {pages.map(([name, Icon], i) => (
            <button
              key={name}
              disabled={!!busy}
              aria-label={labels[i]}
              aria-current={i === page ? "page" : undefined}
              onClick={() => navigate(i)}
            >
              <Icon size={18} />
              {name}
              {i === 1 && <small>{active.length}</small>}
            </button>
          ))}
        </nav>
        <div className="shelf">
          <div className="eyebrow">Latest files</div>
          {active.slice(0, 5).map((d) => (
            <button
              disabled={!!busy}
              key={d.id}
              onClick={() => {
                navigate(1);
                view(d.id);
              }}
            >
              <FileText size={15} className="shrink-0" />
              <span className="truncate">{d.name}</span>
            </button>
          ))}
        </div>
        <div className="foot">
          <ShieldCheck size={17} />
          <div>
            Local storage<small>RAG Document Q&amp;A</small>
          </div>
        </div>
      </aside>
      <section className="body">
        <header>
          <span className="flex items-center gap-2 min-w-0">
            <span className="truncate">{spaceName}</span>
            <span className="dim">/</span>
            <b>{pages[page][0]}</b>
          </span>
          <div className="flex items-center gap-2">
            <button
              className="mode"
              disabled={!!busy}
              onClick={() => navigate(5)}
            >
              <span className={cloud ? "dot amber" : "dot"} />
              {provider === "offline" ? "Evidence only" : provider}
            </button>
            <button
              className="icon"
              aria-label="Toggle theme"
              onClick={() => {
                theme(!dark);
                localStorage.setItem("folio-theme", dark ? "light" : "night");
              }}
            >
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
          </div>
        </header>
        <div className={"desk " + (preview.length ? "split" : "")}>
          <section className="content">
            <div className="row">
              <div>
                <h1>{heading[page]}</h1>
                <p>{desc[page]}</p>
              </div>
              {docs.length > 0 &&
                (page === 1 || (page === 0 && !preview.length)) &&
                addButton}
            </div>
            {busy && (
              <div className="alert" role="status">
                <LoaderCircle className="animate-spin" size={17} />
                {busy}
                {busy === "Searching" && (
                  <button onClick={() => current.current?.abort()}>
                    Stop waiting
                  </button>
                )}
              </div>
            )}
            {error && (
              <div role="alert" className="alert problem">
                {error}
                <button aria-label="Close error" onClick={() => warn("")}>
                  <X size={14} />
                </button>
              </div>
            )}
            {notice && (
              <div className="alert" role="status">
                <Check size={15} />
                {notice}
                <button aria-label="Dismiss" onClick={() => tell("")}>
                  <X size={14} />
                </button>
              </div>
            )}
            <fieldset disabled={!!busy}>
              {!docs.length && !busy && page < 4 && empty}
              {page === 0 && docs.length > 0 && (
                <>
                  <form
                    className="composer"
                    onSubmit={(e) => {
                      e.preventDefault();
                      search();
                    }}
                  >
                    <textarea
                      maxLength={600}
                      aria-label="Question"
                      rows={3}
                      value={query}
                      onChange={(e) => {
                        ask(e.target.value);
                        allow(false);
                      }}
                      placeholder="Ask a question or search for a phrase…"
                      onKeyDown={(e) => {
                        if (
                          e.key === "Enter" &&
                          !e.shiftKey &&
                          !e.nativeEvent.isComposing
                        ) {
                          e.preventDefault();
                          search();
                        }
                      }}
                    />
                    <div className="controls">
                      <select
                        aria-label="Search within"
                        value={scope}
                        onChange={(e) => {
                          filter(e.target.value);
                          show(undefined);
                          read([]);
                          allow(false);
                          follow(false);
                        }}
                      >
                        <option value="">Latest versions</option>
                        {options}
                      </select>
                      <select
                        aria-label="Result limit"
                        value={limit}
                        onChange={(e) => {
                          top(+e.target.value);
                          allow(false);
                        }}
                      >
                        {Array.from({ length: 10 }, (_, i) => (
                          <option key={i} value={i + 1}>
                            Top {i + 1}
                          </option>
                        ))}
                      </select>
                      <button
                        className="primary ml-auto"
                        disabled={!query.trim()}
                      >
                        {provider === "offline" ? "Find evidence" : "Ask model"}
                        <ArrowUp size={17} />
                      </button>
                    </div>
                    {history.length > 0 && (
                      <label className="check">
                        <input
                          type="checkbox"
                          checked={context}
                          onChange={(e) => {
                            follow(e.target.checked);
                            allow(false);
                          }}
                        />
                        Include previous question in this search
                      </label>
                    )}
                    {cloud && (
                      <label className="check">
                        <input
                          type="checkbox"
                          checked={consent}
                          onChange={(e) => allow(e.target.checked)}
                        />
                        Send this question and retrieved passages to {provider}{" "}
                        for this request. Provider fees may apply.
                      </label>
                    )}
                  </form>
                  {isSample && !answer && (
                    <div className="flex flex-wrap gap-2 mt-3">
                      {promptExamples.map((t) => (
                        <button
                          key={t}
                          className="chip"
                          onClick={() => {
                            ask(t);
                            allow(false);
                          }}
                        >
                          {t}
                        </button>
                      ))}
                    </div>
                  )}
                  {!answer && (
                    <>
                      <div className="row sub">
                        <h2>In your library</h2>
                        <button className="link" onClick={() => navigate(1)}>
                          View all
                        </button>
                      </div>
                      <div className="stack">
                        {active.slice(0, 4).map((d) => (
                          <button
                            className="line"
                            key={d.id}
                            onClick={() => view(d.id)}
                          >
                            <FileText size={18} />
                            <b className="truncate flex-1">{d.name}</b>
                            <small>
                              v{d.version} · {quantity(d.count, "passage")}
                            </small>
                            <PanelRight size={15} />
                          </button>
                        ))}
                      </div>
                    </>
                  )}
                  {answer && (
                    <>
                      <div className="row sub">
                        <h2>
                          {answer.status === "generated"
                            ? "Model response"
                            : "Document evidence"}
                        </h2>
                        <small>{answer.ms} ms</small>
                      </div>
                      <small>Search · {answer.query}</small>
                      {answer.note && (
                        <p className="alert problem">{answer.note}</p>
                      )}
                      {answer.status === "insufficient" && (
                        <p className="alert">No supporting passage found.</p>
                      )}
                      {answer.status === "unverified" && (
                        <p className="alert">
                          No model answer passed the citation checks. Review the
                          evidence below.
                        </p>
                      )}
                      {answer.claims.map((claim, i) => {
                        const p = answer.sources.find(
                          (p) => p.ref === claim.ref,
                        )!;
                        return (
                          <div key={i} className="claim">
                            {claim.claim}
                            <button
                              className="tag"
                              onClick={() => view(p.doc, p.id, claim.quote)}
                            >
                              {claim.ref}
                            </button>
                            <blockquote>{claim.quote}</blockquote>
                          </div>
                        );
                      })}
                      {!!answer.claims.length && (
                        <small>
                          Quotes checked against the text. Verify the
                          interpretation yourself.
                        </small>
                      )}
                      <div className="stack mt-4">
                        {answer.sources.map((p) => source(p))}
                      </div>
                    </>
                  )}
                </>
              )}
              {page === 1 && !!docs.length && (
                <>
                  <label className="filter">
                    <Search size={17} />
                    <input
                      placeholder="Filter by file name or type"
                      value={term}
                      onChange={(e) => find(e.target.value)}
                    />
                  </label>
                  <p className="mb-4">
                    Upload the same file name with revised content to add a
                    version.
                  </p>
                  <div className="stack">
                    {docs
                      .filter((d) =>
                        d.name.toLowerCase().includes(term.toLowerCase()),
                      )
                      .map((d) => (
                        <div key={d.id} className="line">
                          <button
                            className="flex-1 min-w-0"
                            aria-label={"Preview " + d.name}
                            onClick={() => view(d.id)}
                          >
                            <FileText className="shrink-0" size={19} />
                            <span className="truncate">
                              <b>{d.name}</b>
                              <small className="block">
                                v{d.version} ·{" "}
                                {d.active ? "Latest" : "Archived"} ·{" "}
                                {quantity(d.count, "passage")} ·{" "}
                                {d.bytes < 1024
                                  ? d.bytes + " B"
                                  : (d.bytes / 1024).toFixed(1) + " KiB"}
                              </small>
                            </span>
                          </button>
                          <button
                            className="icon"
                            aria-label={"Reindex " + d.name}
                            title="Rebuild search index"
                            onClick={() =>
                              run("Rebuilding", async () => {
                                await api(
                                  base + "/" + d.id + "/reindex",
                                  "POST",
                                  {},
                                );
                                tell("Index rebuilt. Cached vectors cleared.");
                              })
                            }
                          >
                            <RefreshCcw size={16} />
                          </button>
                          <button
                            className="icon"
                            aria-label={"Delete " + d.name}
                            title="Delete version"
                            onClick={() => {
                              if (
                                confirm(
                                  "Delete " +
                                    title(d) +
                                    " and its search index? This cannot be undone.",
                                )
                              )
                                void run("Deleting", () =>
                                  api(base + "/" + d.id, "DELETE").then(() =>
                                    load(),
                                  ),
                                );
                            }}
                          >
                            <Trash2 size={16} />
                          </button>
                        </div>
                      ))}
                  </div>
                  <button
                    className="drop"
                    onClick={() => uploader.current?.click()}
                  >
                    <UploadCloud size={18} />
                    Import files · 8 MiB per file
                  </button>
                </>
              )}
              {page === 1 && ws !== "local" && (
                <button
                  className="link mt-5"
                  onClick={() => {
                    if (
                      confirm(
                        "Permanently delete " +
                          spaceName +
                          " and every document inside?",
                      )
                    )
                      void run("Removing workspace", () =>
                        api(root, "DELETE").then(() => load("local")),
                      );
                  }}
                >
                  Remove workspace
                </button>
              )}
              {page === 2 && docs.length > 0 && (
                <>
                  <div className="controls fields">
                    <label>
                      Before
                      <select
                        value={left}
                        onChange={(e) => {
                          setLeft(e.target.value);
                          read([]);
                        }}
                      >
                        <option value="">Choose a file</option>
                        {options}
                      </select>
                    </label>
                    <label>
                      After
                      <select
                        value={right}
                        onChange={(e) => {
                          setRight(e.target.value);
                          read([]);
                        }}
                      >
                        <option value="">Choose a file</option>
                        {options}
                      </select>
                    </label>
                  </div>
                  {!changes && !busy && (
                    <p>
                      Choose two different versions. You can also compare files
                      with different names.
                    </p>
                  )}
                  {changes && (
                    <>
                      <div className="row sub">
                        <h2>{quantity(changes.length, "change")}</h2>
                        <button
                          className="link"
                          onClick={() =>
                            download(
                              "comparison.json",
                              new Blob([JSON.stringify(changes, null, 2)], {
                                type: "application/json",
                              }),
                            )
                          }
                        >
                          <Download size={15} />
                          JSON
                        </button>
                      </div>
                      {changes.map((c, i) => (
                        <article key={i}>
                          <div className="flex items-center gap-2 mb-2">
                            <b>
                              {
                                (
                                  {
                                    insert: "Added",
                                    delete: "Removed",
                                    replace: "Changed",
                                  } as Record<string, string>
                                )[c.kind]
                              }
                            </b>
                            {c.numbers_changed && (
                              <span className="flag">Numbers changed</span>
                            )}
                          </div>
                          <div className="before">
                            {c.before.map((p) => source(p))}
                          </div>
                          <div className="after">
                            {c.after.map((p) => source(p))}
                          </div>
                        </article>
                      ))}
                    </>
                  )}
                </>
              )}
              {page === 3 && !!docs.length && (
                <>
                  <div className="fields controls">
                    <label>
                      Source
                      <select
                        value={doc}
                        onChange={(e) => {
                          choose(e.target.value);
                          extract(undefined);
                          read([]);
                        }}
                      >
                        {options}
                      </select>
                    </label>
                    <label>
                      Extra field labels
                      <input
                        value={keys}
                        placeholder="Owner, Client"
                        onChange={(e) => {
                          configure(e.target.value);
                          extract(undefined);
                        }}
                      />
                    </label>
                  </div>
                  <p>
                    Find dates, currency amounts and lines like “Owner: Finance
                    team”. Separate labels with commas.
                  </p>
                  <div className="controls mt-5">
                    <button className="primary" onClick={() => extractFields()}>
                      Extract fields
                    </button>
                    {!!fields?.length && (
                      <>
                        <button
                          className="secondary"
                          onClick={() => extractFields("csv")}
                        >
                          CSV
                        </button>
                        <button
                          className="secondary"
                          onClick={() =>
                            download(
                              "fields.json",
                              new Blob([JSON.stringify(fields, null, 2)], {
                                type: "application/json",
                              }),
                            )
                          }
                        >
                          JSON
                        </button>
                      </>
                    )}
                  </div>
                  {fields && (
                    <>
                      <h2 className="sub">
                        {quantity(fields.length, "match", "matches")}
                      </h2>
                      <table>
                        <thead>
                          <tr>
                            <th>Field</th>
                            <th>Value</th>
                            <th>Source</th>
                          </tr>
                        </thead>
                        <tbody>
                          {fields.map((f, i) => (
                            <tr key={i}>
                              <td>{f.field}</td>
                              <td>{f.value}</td>
                              <td>
                                <button
                                  className="link"
                                  onClick={() => view(f.doc, f.id, f.value)}
                                >
                                  {f.location}
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </>
                  )}
                </>
              )}
              {page === 4 && (
                <>
                  <div className="stats">
                    {[
                      [active.length, "Current files"],
                      [docs.length, "Versions"],
                      [docs.reduce((n, d) => n + d.count, 0), "Passages"],
                    ].map(([v, n]) => (
                      <div key={n}>
                        <strong>{v}</strong>
                        {n}
                      </div>
                    ))}
                  </div>
                  <Evaluation />
                  <div className="row sub">
                    <h2>Recent searches</h2>
                    {!!history.length && (
                      <button className="link" onClick={forget}>
                        Clear history
                      </button>
                    )}
                  </div>
                  {recent}
                  <p>
                    Up to 10 searches stay in this tab. Switching workspaces or
                    refreshing clears them.
                  </p>
                </>
              )}
              {page === 5 && (
                <div className="settings">
                  <label>
                    Answer mode
                    <select
                      value={provider}
                      onChange={(e) => {
                        setProvider(e.target.value);
                        setKey("");
                        select("");
                        list([]);
                        allow(false);
                        show(undefined);
                      }}
                    >
                      {[
                        "offline",
                        "ollama",
                        "groq",
                        "openai",
                        "compatible",
                      ].map((k, i) => (
                        <option key={k} value={k}>
                          {
                            [
                              "Evidence only · offline",
                              "Ollama · local",
                              "Groq · cloud",
                              "OpenAI · cloud",
                              "Configured compatible endpoint",
                            ][i]
                          }
                        </option>
                      ))}
                    </select>
                  </label>
                  {cloud && (
                    <label>
                      Provider API key
                      <input
                        autoComplete="off"
                        type="password"
                        value={key}
                        onChange={(e) => {
                          setKey(e.target.value);
                          allow(false);
                        }}
                      />
                      <small>
                        Held in this tab until you change mode or refresh. Model
                        discovery sends your key to the selected provider.
                      </small>
                    </label>
                  )}
                  {provider !== "offline" && (
                    <>
                      <label>
                        Chat model
                        <input
                          placeholder="Type or discover an installed model"
                          value={model}
                          onChange={(e) => {
                            select(e.target.value);
                            allow(false);
                          }}
                          list="models"
                        />
                      </label>
                      <button
                        className="secondary"
                        onClick={() =>
                          run("Finding models", async () => {
                            const m = await api<string[]>("models", "POST", {
                              provider,
                              key,
                            });
                            list(m);
                            tell(
                              m.length +
                                " available models. Choose a chat-capable model.",
                            );
                          })
                        }
                      >
                        Discover models
                      </button>
                      <datalist id="models">
                        {models.map((m) => (
                          <option key={m}>{m}</option>
                        ))}
                      </datalist>
                    </>
                  )}
                  <label>
                    Ollama embedding model · optional
                    <input
                      placeholder="Leave empty for keyword search"
                      value={embedding}
                      onChange={(e) => {
                        embed(e.target.value);
                        allow(false);
                      }}
                    />
                    <small>
                      Hybrid search is experimental. Up to 1,500 passages go to
                      local Ollama. First use can be slow. Use a dedicated
                      embedding model.
                    </small>
                  </label>
                  <button
                    className="primary"
                    disabled={
                      provider !== "offline" &&
                      (!model.trim() || (cloud && !key))
                    }
                    onClick={() => navigate(0)}
                  >
                    Return to search
                  </button>
                </div>
              )}
            </fieldset>
          </section>
          {!!preview.length && (
            <section ref={previewEl} className="preview">
              <div className="row">
                <div className="eyebrow">
                  <BookOpen size={16} /> Source preview
                </div>
                <button
                  className="icon"
                  aria-label="Close preview"
                  onClick={() => read([])}
                >
                  <X size={17} />
                </button>
              </div>
              <h2>{title(preview[0])}</h2>
              <small>
                Extracted text · {quantity(preview.length, "passage")}
              </small>
              {preview.map((p) => (
                <div
                  className={selected === p.id ? "piece focus" : "piece"}
                  key={p.id}
                >
                  <small>
                    {p.location} · #{p.position}
                  </small>
                  <div>
                    <Mark
                      text={p.body}
                      needle={p.id === selected ? needle : ""}
                    />
                  </div>
                </div>
              ))}
            </section>
          )}
        </div>
      </section>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
