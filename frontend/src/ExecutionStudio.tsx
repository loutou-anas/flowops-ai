import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, Clock, GitBranch, History, Play, RefreshCw } from "lucide-react";
import type { Workflow } from "./api";
import { listExecutions, runWorkflow, type Execution } from "./executionApi";

const initialTicket = "My order ORD-1001 has not arrived yet. Can you check the delivery?";
const readable = (value: string) => value.replaceAll("_", " ");

export function ExecutionStudio({ workflows,canRun }: { workflows: Workflow[];canRun:boolean }) {
  const [workflowId, setWorkflowId] = useState("");
  const [ticket, setTicket] = useState(initialTicket);
  const [runs, setRuns] = useState<Execution[]>([]);
  const [selected, setSelected] = useState<Execution | null>(null);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [historyError, setHistoryError] = useState("");
  const chosen = workflows.some(w => w.id === workflowId) ? workflowId : (workflows[0]?.id ?? "");
  const load = useCallback(async (pageOffset: number) => {
    setLoading(true);
    setHistoryError("");
    try {
      const page = await listExecutions(pageOffset);
      setRuns(page.items);
      setOffset(page.offset);
      setTotal(page.total);
      setSelected(previous => previous
        ? page.items.find(item => item.id === previous.id) ?? previous
        : page.items[0] ?? null);
    } catch {
      setHistoryError("Unable to load execution history. Retry when services are available.");
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => { void load(0); }, [load]);

  async function execute(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canRun || !chosen || ticket.trim().length < 8 || busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await runWorkflow(chosen, ticket);
      setSelected(result);
      await load(0);
    } catch (err) {
      setError((err instanceof Error ? err.message : "Execution request failed.") + " Check history before retrying.");
      await load(0);
    } finally {
      setBusy(false);
    }
  }

  return <section className="agent-section" id="executions">
    <header className="agent-heading">
      <div><p className="eyebrow">WORKSPACE / EXECUTIONS</p><h2>Workflow execution studio</h2>
        <p className="muted">Run the support triage graph and inspect persisted node outcomes.</p></div>
      <button className="secondary" disabled={loading || busy} onClick={() => void load(offset)}><RefreshCw size={16}/> Refresh history</button>
    </header>
    <div className="graph-strip" aria-label="Workflow graph">
      {["Intake", "Classify", "Authorize", "Tool / skip / block", "Recommend"].map((node, i) =>
        <div className="graph-stage" key={node}>{i > 0 && <ArrowRight size={15}/>}<span>{node}</span></div>)}
    </div>
    <div className="content-grid agent-grid">
      <section className="panel">
        <div className="panel-heading"><div><h2>New execution</h2><p className="muted">Each draft uses the same fixed support triage graph in Phase 2.</p></div><GitBranch size={20}/></div>
        {error && <div className="message error" role="alert">{error}</div>}
        <form onSubmit={execute}>
          <label htmlFor="run-workflow">Workflow draft</label>
          <select id="run-workflow" value={chosen} disabled={!canRun || busy || !chosen} onChange={e => setWorkflowId(e.target.value)}>
            {!workflows.length && <option value="">Create a workflow first</option>}
            {workflows.map(w => <option value={w.id} key={w.id}>{w.name}</option>)}
          </select>
          <p className="muted">Choose a draft from the current workflow list page.</p>
          <label htmlFor="run-ticket">Fictional customer request</label>
          <textarea id="run-ticket" rows={5} value={ticket} maxLength={2000} disabled={!canRun || busy} onChange={e => setTicket(e.target.value)}/>
          <small className="counter">{ticket.length}/2000</small>
          <button className="primary" type="submit" disabled={!canRun || !chosen || ticket.trim().length < 8 || busy || loading}><Play size={17}/>{busy ? "Executing graph…" : "Run workflow"}</button>
        </form>
        <div className="note"><strong>Read-only simulation</strong><p>Only metadata, structured results and node outcomes are stored. No raw ticket is saved in the execution table. No business action is performed.</p></div>
      </section>
      <section className="panel">
        <div className="panel-heading"><div><h2>Execution detail</h2><p className="muted">Recorded outcome and node trace</p></div>{selected && <span className={`run-status run-${selected.status}`}>{selected.status}</span>}</div>
        {!selected ? <div className="empty"><History size={34}/><h3>No execution selected</h3><p>Run a workflow or select an execution below.</p></div> :
        <div className="agent-result">
          <div className="result-info"><strong>{selected.workflow_name}</strong><span>{selected.latency_ms === null ? "Pending" : `${selected.latency_ms} ms`}</span></div>
          <div className="result-info"><span>{selected.mode === "local_llm" ? `Local LLM · ${selected.model}` : "Deterministic demo"}</span><span>{new Date(selected.created_at).toLocaleString()}</span></div>
          <p className="run-id">{selected.id}</p>
          {selected.status === "running" && <div className="note"><strong>Not finalized</strong><p>Refresh history. A server interruption may leave a running record; automatic recovery is not enabled.</p></div>}
          {selected.error && <div className="message error" role="alert">{selected.error}</div>}
          {selected.result && <><dl>
            <div><dt>Intent</dt><dd>{readable(selected.result.intent)}</dd></div>
            <div><dt>Priority</dt><dd><span className={`priority priority-${selected.result.priority}`}>{selected.result.priority}</span></dd></div>
            <div><dt>Tool</dt><dd>{readable(selected.result.tool.name)} · {readable(selected.result.tool.status)}</dd></div>
            {Object.entries(selected.result.tool.evidence).map(([key, value]) => <div key={key}><dt>{readable(key)}</dt><dd>{value}</dd></div>)}
          </dl><div className="recommendation"><strong><CheckCircle2 size={16}/> Human review required</strong><p>{selected.result.recommendation}</p></div></>}
          <ol className="trace-list">{selected.trace.map((step, i) =>
            <li key={`${step.node}-${i}`}><div><strong>{readable(step.node)}</strong><span className={`trace-${step.status}`}>{step.status} · {step.duration_ms} ms</span></div><p>{step.detail}</p></li>)}</ol>
        </div>}
      </section>
    </div>
    <section className="panel run-history">
      <div className="panel-heading"><div><h2><History size={18}/> Execution history</h2><p className="muted">Stored in PostgreSQL; select a row to inspect it.</p></div><span className="count">{total}</span></div>
      {historyError && <div className="message error" role="alert">{historyError}</div>}
      {loading ? <p className="muted">Loading history…</p> : !runs.length ? <p className="muted">No execution records yet.</p> :
      <ul className="run-list">{runs.map(run => <li key={run.id}><button type="button" className={run.id === selected?.id ? "run-row selected" : "run-row"} onClick={() => setSelected(run)} disabled={busy}>
        <div><strong>{run.workflow_name}</strong><small><Clock size={12}/>{new Date(run.created_at).toLocaleString()} · {run.mode === "local_llm" ? run.model : "Demo"}</small></div>
        <span className={`run-status run-${run.status}`}>{run.status}</span>
        <span>{run.latency_ms === null ? "—" : `${run.latency_ms} ms`}</span><ArrowRight size={17}/>
      </button></li>)}</ul>}
      <div className="pagination"><span>{total ? `${offset+1}–${Math.min(offset+10,total)} of ${total}` : "0 executions"}</span>
        <div><button className="icon-button" aria-label="Previous executions" disabled={busy || loading || offset === 0} onClick={() => void load(offset-10)}><ArrowLeft size={18}/></button><button className="icon-button" aria-label="Next executions" disabled={busy || loading || offset+10 >= total} onClick={() => void load(offset+10)}><ArrowRight size={18}/></button></div>
      </div>
    </section>
  </section>;
}
