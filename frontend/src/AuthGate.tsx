import { useState, useEffect, type FormEvent } from "react";
import { ShieldCheck, Workflow } from "lucide-react";
import { App } from "./App";
import { login, type User } from "./authApi";
import { setAccessToken, setUnauthorizedHandler } from "./api";

export function AuthGate() {
  const [user,setUser]=useState<User|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    setUnauthorizedHandler(()=>{setUser(null);setError("Your session expired or was revoked. Sign in again.");});
    return ()=>setUnauthorizedHandler(undefined);
  },[]);
  function logout(){setAccessToken(null);setUser(null);setError("");}
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    if(busy)return;
    const form=event.currentTarget;
    const credentials=new FormData(form);
    const username=String(credentials.get("username")??"").trim();
    const password=String(credentials.get("password")??"");
    if(!username||!password){setError("Enter your username and password.");return;}
    setBusy(true);setError("");
    try {
      const result=await login(username,password);
      setAccessToken(result.access_token);
      setUser(result.user);
    } catch(err) {
      setError(err instanceof Error?err.message:"Could not sign in.");
    } finally {form.reset();setBusy(false);}
  }
  if(user)return <App user={user} onLogout={logout}/>;
  return <div className="login-layout">
    <section className="panel login-panel">
      <div className="brand"><div className="brand-mark"><Workflow size={25}/></div><div>FlowOps <span>AI</span><small>Workflow Studio</small></div></div>
      <h1>Sign in</h1><p className="muted">Access your local workflow workspace.</p>
      {error&&<div className="message error" role="alert">{error}</div>}
      <form onSubmit={submit}>
        <label htmlFor="username">Username</label>
        <input id="username" name="username" autoComplete="username" maxLength={64} required disabled={busy}/>
        <label htmlFor="password">Password</label>
        <input id="password" name="password" type="password" autoComplete="current-password" maxLength={128} required disabled={busy}/>
        <button className="primary" disabled={busy}>{busy?"Signing in…":"Sign in"}</button>
      </form>
      <div className="note"><strong><ShieldCheck size={16}/> Local accounts</strong><p>Use the account created with the bootstrap command. Sessions expire after 30 minutes or when the page is reloaded.</p></div>
    </section>
  </div>;
}
