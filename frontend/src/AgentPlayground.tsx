import { useEffect, useState, type FormEvent } from "react";
import { BrainCircuit, CheckCircle2, FlaskConical, ShieldCheck, RefreshCw } from "lucide-react";
import { agentStatus, analyzeTicket, type Status, type Result } from "./agentApi";

const examples = [
  { label: "Late order", ticket: "My order ORD-1001 has not arrived yet. Can you check the delivery?" },
  { label: "Refund", ticket: "I would like a refund for an item that I received yesterday." },
  { label: "Account access", ticket: "Urgent: I am locked out of my account and cannot reset my password." },
  { label: "Unknown order", ticket: "Please check the delivery status of order ORD-9999." },
];

const readable = (value: string) => value.replaceAll("_", " ");

export function AgentPlayground({canRun}: {canRun:boolean}) {
  const [status, setStatus] = useState<Status | null>(null);
  const [ticket, setTicket] = useState(examples[0].ticket);
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");
  async function checkStatus() {
    setChecking(true);
    try {
      setStatus(await agentStatus());
      setError("");
    } catch {
      setStatus(null);
      setError("Agent provider could not be reached.");
    } finally {
      setChecking(false);
    }
  }
  useEffect(() => { void checkStatus(); }, []);

  async function analyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canRun || busy || ticket.trim().length < 8 || !status?.available) return;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await analyzeTicket(ticket));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed.");
    } finally {
      setBusy(false);
    }
  }

  return <section id="agent" className="agent-section">
    <header className="agent-heading">
      <div><p className="eyebrow">WORKSPACE / AGENT PLAYGROUND</p><h2>Support triage agent</h2><p className="muted">Test structured decisions and restricted read-only tools.</p></div>
      <button type="button" className="secondary" disabled={busy || checking} onClick={() => void checkStatus()}><RefreshCw size={17}/> {checking ? "Checking" : "Check provider"}</button>
    </header>
    <div className="agent-provider">
      {status?.mode === "local_llm" ? <BrainCircuit size={20} /> : <FlaskConical size={20}/>}
      <div><strong>{status?.mode === "local_llm" ? "Local LLM" : status?.mode === "deterministic_demo" ? "Deterministic demo — not an LLM" : "Provider unavailable"}</strong><p className="muted">{status?.model || (status?.mode === "deterministic_demo" ? "Rule-based test fixture" : "Check provider connection")}</p></div>
      <span className={status?.available ? "provider-ready" : "provider-offline"}>{status?.available ? "Ready" : "Unavailable"}</span>
    </div>
    {error && <div className="message error" role="alert">{error}</div>}
    <div className="content-grid agent-grid">
      <section className="panel">
        <div className="panel-heading"><div><h2>Ticket</h2><p className="muted">Use fictional customer requests only.</p></div></div>
        <div className="examples">{examples.map(example => <button type="button" className="secondary" key={example.label} disabled={!canRun || busy} onClick={() => {setTicket(example.ticket); setResult(null);}}>{example.label}</button>)}</div>
        <form onSubmit={analyze}>
          <label htmlFor="agent-ticket">Customer request</label>
          <textarea id="agent-ticket" rows={7} maxLength={2000} required minLength={8} value={ticket} disabled={!canRun || busy} onChange={event => {setTicket(event.target.value);setResult(null);}}/>
          <small className="counter">{ticket.length}/2000</small>
          <button className="primary" disabled={!canRun || busy || !status?.available || ticket.trim().length < 8} type="submit"><BrainCircuit size={18}/>{busy ? "Analyzing… (local CPU may take a minute)" : "Analyze ticket"}</button>
        </form>
        <div className="note"><strong><ShieldCheck size={16}/> Human review required</strong><p>Tools read fabricated order data and demo policies. No refunds, emails or account changes are performed.</p></div>
      </section>
      <section className="panel">
        <div className="panel-heading"><div><h2>Agent result</h2><p className="muted">Validated structured decision</p></div></div>
        {busy ? <div className="empty" role="status">Analyzing the ticket…</div> : result ? <div className="agent-result" aria-live="polite">
          <div className="result-info"><span>{result.mode === "local_llm" ? "Local LLM" : "Deterministic demo"}</span><span>{result.latency_ms} ms</span></div>
          <dl><div><dt>Intent</dt><dd>{readable(result.intent)}</dd></div><div><dt>Priority</dt><dd><span className={`priority priority-${result.priority}`}>{result.priority}</span></dd></div></dl>
          <div className="tool-box"><div className="tool-heading"><strong>{readable(result.tool.name)}</strong><span>{readable(result.tool.status)}</span></div>
            {Object.keys(result.tool.evidence).length ? <dl>{Object.entries(result.tool.evidence).map(([key,value]) => <div key={key}><dt>{readable(key)}</dt><dd>{value}</dd></div>)}</dl> : <p className="muted">No tool evidence returned.</p>}
          </div>
          <div className="recommendation"><strong><CheckCircle2 size={18}/> Recommended next step</strong><p>{result.recommendation}</p></div>
          <p className="muted">No business action was executed.</p>
        </div> : <div className="empty"><div className="empty-icon"><BrainCircuit size={30}/></div><h3>No result yet</h3><p>Analyze a demo ticket to inspect the decision.</p></div>}
      </section>
    </div>
  </section>;
}
