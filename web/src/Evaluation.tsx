import { useState } from "react";
import { Play, Download } from "lucide-react";
import { api, download } from "./api";

type Report = {
  answerable: number;
  unsupported: number;
  recall_at_5: number;
  unsupported_no_results: number;
  mrr: number;
  latency_ms_p50: number;
  non_first_or_false_positive: [string, number | string][];
};
function percent(x: number) {
  return (100 * x).toFixed(1) + "%";
}

export function Evaluation() {
  const [report, show] = useState<Report>();
  const [running, work] = useState(false);
  const [error, warn] = useState("");
  async function run() {
    show(undefined);
    work(true);
    warn("");
    try {
      show(await api<Report>("evaluation", "POST"));
    } catch (e) {
      warn(
        e instanceof Error
          ? e.message
          : "Evaluation failed. Check the local server.",
      );
    } finally {
      work(false);
    }
  }
  return (
    <article className="mt-6">
      <div className="row">
        <h2>Retrieval evaluation</h2>
        <button className="secondary" disabled={running} onClick={run}>
          <Play size={15} />
          {running ? "Evaluating…" : "Run evaluation"}
        </button>
      </div>
      <p className="mb-4">
        Offline keyword search on synthetic documents. Your files and models
        stay out of this test.
      </p>
      {error && (
        <p role="alert" className="alert problem">
          {error}
        </p>
      )}
      {report && (
        <div aria-live="polite">
          <div className="stats flex-wrap">
            <div>
              <strong>{percent(report.recall_at_5)}</strong>
              <span>Recall@5</span>
            </div>
            <div>
              <strong>{report.mrr.toFixed(3)}</strong>
              <span>Mean reciprocal rank</span>
            </div>
            <div>
              <strong>{percent(report.unsupported_no_results)}</strong>
              <span>Unsupported queries with no results</span>
            </div>
          </div>
          <p>
            {report.answerable} answerable questions · {report.unsupported}{" "}
            unsupported · {report.latency_ms_p50} ms median search
          </p>
          <div className="row mt-4">
            <b>Missed, lower ranked or unexpected results</b>
            <button
              className="link"
              onClick={() =>
                download(
                  "retrieval.json",
                  new Blob([JSON.stringify(report, null, 2)], {
                    type: "application/json",
                  }),
                )
              }
            >
              <Download size={15} /> JSON
            </button>
          </div>
          {report.non_first_or_false_positive.length === 0 && (
            <p>None in this run.</p>
          )}
          {report.non_first_or_false_positive.map(([q, rank]) => (
            <p key={q}>
              {q} ·{" "}
              {rank === 0
                ? "Missed"
                : typeof rank === "number"
                  ? "Rank " + rank
                  : rank}
            </p>
          ))}
        </div>
      )}
    </article>
  );
}
