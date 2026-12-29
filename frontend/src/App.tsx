import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Activity, ArrowLeft, ArrowRight, Database, GitBranch, Layers, Plus, RefreshCw, ShieldCheck, Trash2, Workflow as WorkflowIcon } from "lucide-react";
import { createWorkflow, deleteWorkflow, listWorkflows, request, type Health, type Workflow } from "./api";

import { AgentPlayground } from "./AgentPlayground";
import { ExecutionStudio } from "./ExecutionStudio";
import { JobStudio } from "./JobStudio";

import type { User } from "./authApi";

const PAGE_SIZE = 20;

export function App({user,onLogout}: {user:User;onLogout:()=>void}) {
  const canRun=user.role!=="reviewer";
  const canReview=user.role!=="operator";
  const [items, setItems] = useState<Workflow[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [health, setHealth] = useState<Health | null>(null);
  const [ready, setReady] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  const load = useCallback(async (pageOffset: number) => {
    setLoading(true);
    setError("");
    const [liveness, readiness, page] = await Promise.allSettled([
      request<Health>("/health"), request("/ready"), listWorkflows(pageOffset),
    ]);
    setHealth(liveness.status === "fulfilled" ? liveness.value : null);
    setReady(readiness.status === "fulfilled");
    if (page.status === "fulfilled") {
      setItems(page.value.items);
      setTotal(page.value.total);
      setOffset(page.value.offset);
    } else {
      setItems([]);
      setTotal(0);
      setError("Unable to load workflow drafts. Check services and retry.");
    }
    setLoading(false);
  }, []);

  useEffect(() => { void load(0); }, [load]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canRun || !name.trim() || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await createWorkflow(name.trim(), description.trim());
      setName("");
      setDescription("");
      setNotice("Workflow draft saved.");
      await load(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save draft.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(item: Workflow) {
    if (user.role !== "admin" || busy || !window.confirm(`Delete draft "${item.name}"?`)) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await deleteWorkflow(item.id);
      setNotice("Workflow draft deleted.");
      await load(items.length === 1 && offset > 0 ? Math.max(0, offset - PAGE_SIZE) : offset);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to delete draft.");
    } finally {
      setBusy(false);
    }
  }

  const disabled = loading || busy;
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><WorkflowIcon size={25} /></div><div>FlowOps <span>AI</span><small>Workflow Studio</small></div></div>
        <nav aria-label="Workspace">
          <a className="nav-active" href="#workflows"><Layers size={19} /> Workflows</a>
          <a href="#system"><Activity size={19} /> System status</a>
          <a href="#agent"><GitBranch size={19} /> Agent playground</a>
          <a href="#executions"><Activity size={19} /> Executions</a>
          <a href="#jobs"><ShieldCheck size={19} /> Jobs & approvals</a>
        </nav>
        <div className="account-box"><strong>{user.username}</strong><span className="run-status job-approved">{user.role}</span><button className="secondary" onClick={onLogout}>Sign out</button></div><div className="sidebar-foot"><span className="env-dot" /> Local workspace <small>v0.5.0</small></div>
      </aside>
      <main>
        <header><div><p className="eyebrow">WORKSPACE / WORKFLOWS</p><h1>Workflow Studio</h1><p className="muted">Create and manage draft automation workflows.</p></div>
          <button className="secondary" disabled={disabled} onClick={() => void load(offset)}><RefreshCw size={17} /> Refresh</button>
        </header>
        <section className="metrics" id="system" aria-label="System status">
          <article><div className="metric-icon mint"><Layers size={20}/></div><p>Workflow drafts</p><strong>{loading ? "—" : total}</strong><small>Persisted in PostgreSQL</small></article>
          <article><div className="metric-icon blue"><Activity size={20}/></div><p>API service</p><strong>{loading ? "Checking" : health ? "Online" : "Offline"}</strong><small>{health ? `FastAPI · v${health.version}` : "Health check"}</small></article>
          <article><div className="metric-icon amber"><Database size={20}/></div><p>Database</p><strong>{loading ? "Checking" : ready ? "Ready" : "Unavailable"}</strong><small>Connection + schema</small></article>
        </section>
        <div className="content-grid" id="workflows">
          <section className="panel library">
            <div className="panel-heading"><div><h2>Workflows</h2><p className="muted">Your saved drafts</p></div><span className="count">{total}</span></div>
            {error && <div className="message error" role="alert">{error}</div>}
            {notice && <div className="message success" role="status">{notice}</div>}
            {loading ? <p className="empty">Loading workflows…</p> : items.length === 0 ? (
              <div className="empty"><div className="empty-icon"><WorkflowIcon size={30}/></div><h3>No workflow drafts</h3><p>Create your first draft to get started.</p></div>
            ) : <ul className="workflow-list">
              {items.map((item) => <li key={item.id}><div className="workflow-icon"><GitBranch size={21}/></div><div className="workflow-info"><strong>{item.name}</strong><p>{item.description || "No description"}</p><small>{new Date(item.created_at).toLocaleDateString()}</small></div><span className="draft">Draft</span><button className="icon-button" disabled={disabled || user.role !== "admin"} aria-label={`Delete ${item.name}`} onClick={() => void remove(item)}><Trash2 size={18}/></button></li>)}
            </ul>}
            <div className="pagination"><span>{total ? `${offset+1}–${Math.min(offset+PAGE_SIZE,total)} of ${total}` : "0 drafts"}</span><div><button className="icon-button" aria-label="Previous page" disabled={disabled || offset === 0} onClick={() => void load(offset-PAGE_SIZE)}><ArrowLeft size={18}/></button><button className="icon-button" aria-label="Next page" disabled={disabled || offset+PAGE_SIZE >= total} onClick={() => void load(offset+PAGE_SIZE)}><ArrowRight size={18}/></button></div></div>
          </section>
          <section className="panel create">
            <div className="panel-heading"><div><h2>Create workflow</h2><p className="muted">Save an automation definition.</p></div></div>
            <form onSubmit={submit}>
              {!canRun && <p className="muted">Reviewer access: view existing drafts and review jobs.</p>}
              <label htmlFor="name">Workflow name</label>
              <input id="name" disabled={!canRun} value={name} maxLength={80} required placeholder="Customer support triage" onChange={(e) => setName(e.target.value)}/>
              <label htmlFor="description">Description <span>Optional</span></label>
              <textarea id="description" disabled={!canRun} value={description} maxLength={400} rows={5} placeholder="Classify incoming support requests…" onChange={(e) => setDescription(e.target.value)}/>
              <small className="counter">{description.length}/400</small>
              <button className="primary" disabled={!canRun || disabled || !ready || !name.trim()} type="submit"><Plus size={18}/>{busy ? "Working…" : "Create draft"}</button>
            </form>
            <div className="note"><strong>Workflow drafts</strong><p>Run a draft in the execution studio using the fixed support triage graph.</p></div>
          </section>
        </div>
        <AgentPlayground canRun={canRun} />
        <ExecutionStudio workflows={items} canRun={canRun} />
        <JobStudio workflows={items} canRun={canRun} canReview={canReview} />
      </main>
    </div>
  );
}
