import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, Clock, Play, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import type { Workflow } from "./api";
import { cancelJob, getJob, listJobs, reviewJob, retryJob, submitJob, type Job, type JobDetail } from "./jobApi";

const label = (value: string) => value.replaceAll("_", " ");
const active = (job: Job | null) => job?.status === "queued" || job?.status === "running";

export function JobStudio({ workflows,canRun,canReview }: { workflows: Workflow[];canRun:boolean;canReview:boolean }) {
  const [workflowId,setWorkflowId]=useState("");
  const [ticket,setTicket]=useState("My order ORD-1001 has not arrived yet. Can you check the delivery?");
  const [jobs,setJobs]=useState<Job[]>([]);
  const [selected,setSelected]=useState<JobDetail|null>(null);
  const [offset,setOffset]=useState(0);
  const [total,setTotal]=useState(0);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [pollError,setPollError]=useState("");
  const [notice,setNotice]=useState("");
  const sequence=useRef(0);
  const current=useRef<string|null>(null);
  const chosen=workflows.some(w=>w.id===workflowId)?workflowId:(workflows[0]?.id??"");

  const record=useCallback((detail: JobDetail)=>{
    current.current=detail.id;
    setSelected(detail);
    setJobs(rows=>rows.map(row=>row.id===detail.id?detail:row));
  },[]);

  const load=useCallback(async(pageOffset:number,focus?:string)=>{
    const seq=++sequence.current;
    setLoading(true);
    try{
      const page=await listJobs(pageOffset);
      if(seq!==sequence.current)return;
      setJobs(page.items);setOffset(page.offset);setTotal(page.total);
      const desired=focus??current.current??page.items[0]?.id;
      if(desired){
        const detail=await getJob(desired);
        if(seq===sequence.current)record(detail);
      }
    }catch(err){
      if(seq===sequence.current)setError(err instanceof Error?err.message:"Unable to load jobs.");
    }finally{
      if(seq===sequence.current)setLoading(false);
    }
  },[record]);
  useEffect(()=>{void load(0);return()=>{sequence.current++;};},[load]);

  const selectedId=selected?.id;
  const isActive=active(selected);
  useEffect(()=>{
    if(!selectedId||!isActive||busy||loading)return;
    let disposed=false;
    let timer:ReturnType<typeof setTimeout>;
    const poll=async()=>{
      try{
        const detail=await getJob(selectedId);
        if(!disposed&&current.current===selectedId){record(detail);setPollError("");}
      }catch{
        if(!disposed)setPollError("Automatic refresh failed. Use Refresh jobs to reconnect.");
      }finally{
        if(!disposed)timer=setTimeout(poll,2000);
      }
    };
    timer=setTimeout(poll,2000);
    return()=>{disposed=true;clearTimeout(timer);};
  },[selectedId,isActive,busy,loading,record]);

  async function choose(id:string){
    if(busy||loading)return;
    setError("");setPollError("");setLoading(true);
    const seq=++sequence.current;
    try{const detail=await getJob(id);if(seq===sequence.current)record(detail);}
    catch(err){if(seq===sequence.current)setError(err instanceof Error?err.message:"Unable to load job.");}
    finally{if(seq===sequence.current)setLoading(false);}
  }
  async function action(fn:()=>Promise<JobDetail>, text:string, resetPage=false){
    if(busy||loading)return;
    setBusy(true);setError("");setNotice("");setPollError("");
    try{
      const detail=await fn();
      record(detail);setNotice(detail.status==="failed"?"Job saved as failed. Inspect its error and retry if appropriate.":text);
      await load(resetPage?0:offset,detail.id);
    }catch(err){
      setError((err instanceof Error?err.message:"Operation failed.")+" Refresh history before retrying.");
      await load(offset);
    }finally{setBusy(false);}
  }
  function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    if(!canRun||!chosen||ticket.trim().length<8)return;
    void action(()=>submitJob(chosen,ticket),"Background job submitted.",true);
  }
  const disabled=busy||loading;
  return <section className="agent-section" id="jobs">
    <header className="agent-heading">
      <div><p className="eyebrow">WORKSPACE / APPROVALS</p><h2>Background jobs & reviews</h2>
      <p className="muted">Queue analysis, inspect its evidence, then explicitly approve or reject the simulated action.</p></div>
      <button className="secondary" disabled={disabled} onClick={()=>{setError("");setPollError("");void load(offset);}}><RefreshCw size={16}/> Refresh jobs</button>
    </header>
    <div className="graph-strip" aria-label="Background job stages">
      {["Queued","Running","Pending review","Approve / reject"].map((name,i)=><div className="graph-stage" key={name}>{i>0&&<ArrowRight size={15}/>}<span>{name}</span></div>)}
    </div>
    {error&&<div className="message error" role="alert">{error}</div>}
    {pollError&&<div className="message error" role="alert">{pollError}</div>}
    {notice&&<div className="message success" role="status">{notice}</div>}
    <div className="content-grid agent-grid">
      <section className="panel">
        <div className="panel-heading"><div><h2>Submit background job</h2><p className="muted">Celery worker · Redis queue · fixed support triage graph</p></div><Clock size={20}/></div>
        <form onSubmit={submit}>
          <label htmlFor="job-workflow">Workflow draft</label>
          <select id="job-workflow" value={chosen} disabled={!canRun||disabled||!chosen} onChange={e=>setWorkflowId(e.target.value)}>
            {!workflows.length&&<option value="">Create a workflow first</option>}
            {workflows.map(w=><option value={w.id} key={w.id}>{w.name}</option>)}
          </select>
          <label htmlFor="job-ticket">Fictional customer request</label>
          <textarea id="job-ticket" value={ticket} maxLength={2000} rows={5} disabled={!canRun||busy} onChange={e=>setTicket(e.target.value)}/>
          <small className="counter">{ticket.length}/2000</small>
          <button className="primary" disabled={!canRun||disabled||!chosen||ticket.trim().length<8}><Play size={17}/>{busy?"Working…":"Queue job"}</button>
        </form>
        <div className="note"><strong><ShieldCheck size={16}/> Local simulation only</strong><p>Ticket text is held temporarily in PostgreSQL while queued or running, then cleared on completion, failure or cancellation. Redis receives only a job identifier. No messages, refunds or account changes are sent.</p></div>
      </section>
      <section className="panel">
        <div className="panel-heading"><div><h2>Job detail</h2><p className="muted">Status, structured result and review audit</p></div>{selected&&<span className={`run-status job-${selected.status}`}>{label(selected.status)}</span>}</div>
        {!selected?<div className="empty"><Clock size={34}/><h3>No job selected</h3><p>Submit a job or select one below.</p></div>:
        <div className="agent-result">
          <div className="result-info"><strong>{selected.workflow_name}</strong><span>Attempt {selected.attempt}/3</span></div>
          <p className="run-id">{selected.id}</p>
          <dl><div><dt>Submitted by</dt><dd>{selected.submitted_by??"Legacy / unavailable"}</dd></div>{selected.reviewed_at&&<div><dt>Reviewed by</dt><dd>{selected.reviewed_by??"Legacy / unavailable"}</dd></div>}</dl>
          {selected.status==="pending_review"&&!canReview&&<p className="muted">Waiting for an authorized reviewer.</p>}
          {selected.retry_of&&<p className="run-id">Retry of {selected.retry_of}</p>}
          {isActive&&<div className="note"><strong>Background processing</strong><p>Selected job refreshes automatically. Cancellation prevents publication of a late result but cannot interrupt an in-flight model call.</p></div>}
          {selected.error&&<div className="message error">{selected.error}</div>}
          {selected.result&&<>
            <div className="result-info"><span>{selected.result.mode==="local_llm"?`Local LLM · ${selected.result.model}`:"Deterministic demo"}</span><span>{selected.result.latency_ms} ms graph</span></div>
            <dl><div><dt>Intent</dt><dd>{label(selected.result.intent)}</dd></div><div><dt>Priority</dt><dd>{selected.result.priority}</dd></div><div><dt>Tool</dt><dd>{label(selected.result.tool.name)} · {label(selected.result.tool.status)}</dd></div>
            {Object.entries(selected.result.tool.evidence).map(([key,value])=><div key={key}><dt>{label(key)}</dt><dd>{value}</dd></div>)}</dl>
            <div className="recommendation"><strong>Recommendation</strong><p>{selected.result.recommendation}</p></div>
          </>}
          {selected.status==="pending_review"&&canReview&&<div className="review-actions"><p className="muted">Approving records the reviewed recommendation in the demo audit only. It performs no real business action.</p>
            <button className="primary" disabled={disabled} onClick={()=>{if(window.confirm("Approve this simulated recommendation?"))void action(()=>reviewJob(selected.id,"approve"),"Simulated approval recorded.");}}><CheckCircle2 size={17}/> Approve simulation</button>
            <button className="secondary reject-button" disabled={disabled} onClick={()=>void action(()=>reviewJob(selected.id,"reject"),"Recommendation rejected. No action recorded.")}><XCircle size={17}/> Reject</button>
          </div>}
          {selected.status==="approved"&&<div className="message success">Simulated action recorded: reviewed recommendation. No external action performed.</div>}
          {selected.status==="rejected"&&<div className="note"><strong>Rejected</strong><p>No simulated action was authorized.</p></div>}
          {isActive&&canRun&&<button className="secondary reject-button" disabled={disabled} onClick={()=>{if(window.confirm("Cancel this job? Its pending input will be cleared."))void action(()=>cancelJob(selected.id),"Job cancelled.");}}>Cancel job</button>}
          {canRun&&(selected.status==="failed"||selected.status==="cancelled")&&selected.attempt<3&&selected.workflow_id&&<button className="secondary" disabled={disabled||ticket.trim().length<8} onClick={()=>{if(window.confirm("Retry with the current fictional ticket in the form?"))void action(()=>retryJob(selected.id,ticket),"New retry attempt submitted.",true);}}>Retry with ticket above</button>}
          <h3>State history</h3>
          <ol className="trace-list">{selected.events.map((event,i)=><li key={i}><div><strong>{label(event.status)}</strong><span>{new Date(event.created_at).toLocaleTimeString()}</span></div>{event.actor&&<p>Actor: {event.actor}</p>}</li>)}</ol>
          {!!selected.trace.length&&<><h3>Graph trace</h3><ol className="trace-list">{selected.trace.map((step,i)=><li key={i}><div><strong>{label(step.node)}</strong><span className={`trace-${step.status}`}>{step.status} · {step.duration_ms} ms</span></div><p>{step.detail}</p></li>)}</ol></>}
        </div>}
      </section>
    </div>
    <section className="panel run-history">
      <div className="panel-heading"><div><h2>Job history</h2><p className="muted">Previous attempts and review outcomes are retained.</p></div><span className="count">{total}</span></div>
      {loading?<p className="muted">Loading jobs…</p>:!jobs.length?<p className="muted">No background jobs yet.</p>:<ul className="run-list">{jobs.map(job=><li key={job.id}><button type="button" className={job.id===selectedId?"run-row selected":"run-row"} disabled={disabled} onClick={()=>void choose(job.id)}>
        <div><strong>{job.workflow_name}</strong><small>{new Date(job.created_at).toLocaleString()} · Attempt {job.attempt}</small></div>
        <span className={`run-status job-${job.status}`}>{label(job.status)}</span><span>{job.result?.model??"—"}</span><ArrowRight size={17}/>
      </button></li>)}</ul>}
      <div className="pagination"><span>{total?`${offset+1}–${Math.min(offset+10,total)} of ${total}`:"0 jobs"}</span><div><button className="icon-button" aria-label="Previous jobs" disabled={disabled||offset===0} onClick={()=>void load(offset-10)}><ArrowLeft size={18}/></button><button className="icon-button" aria-label="Next jobs" disabled={disabled||offset+10>=total} onClick={()=>void load(offset+10)}><ArrowRight size={18}/></button></div></div>
    </section>
  </section>;
}
