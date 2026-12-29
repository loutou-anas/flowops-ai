import { useState, useEffect, type FormEvent } from "react";
import { ShieldCheck, Workflow } from "lucide-react";
import { App } from "./App";
import { login, type User } from "./authApi";
import { setAccessToken, setUnauthorizedHandler } from "./api";

export function AuthGate() {
  const [user,setUser]=useState<User|null>(null);
  const [username,setUsername]=useState("");
  const [password,setPassword]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    setUnauthorizedHandler(()=>{setUser(null);setError("Your session expired or was revoked. Sign in again.");});
    return ()=>setUnauthorizedHandler(undefined);
  },[]);
  function logout(){setAccessToken(null);setUser(null);setPassword("");setError("");}
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    if(busy)return;
    setBusy(true);setError("");
    try {
      const result=await login(username.trim(),password);
      setAccessToken(result.access_token);
      setUser(result.user);
    } catch(err) {
      setError(err instanceof Error?err.message:"Could not sign in.");
    } finally {setPassword("");setBusy(false);}
  }
  if(user)return <App user={user} onLogout={logout}/>;
  return <div className="login-layout">
    <section className="panel login-panel">
      <div className="brand"><div className="brand-mark"><Workflow size={25}/></div><div>FlowOps <span>AI</span><small>Workflow Studio</small></div></div>
      <h1>Sign in</h1><p className="muted">Access your local workflow workspace.</p>
      {error&&<div className="message error" role="alert">{error}</div>}
      <form onSubmit={submit}>
        <label htmlFor="username">Username</label>
        <input id="username" autoComplete="username" maxLength={64} required value={username} disabled={busy} onChange={e=>setUsername(e.target.value)}/>
        <label htmlFor="password">Password</label>
        <input id="password" type="password" autoComplete="current-password" maxLength={128} required value={password} disabled={busy} onChange={e=>setPassword(e.target.value)}/>
        <button className="primary" disabled={busy||!username.trim()||!password}>{busy?"Signing in…":"Sign in"}</button>
      </form>
      <div className="note"><strong><ShieldCheck size={16}/> Local accounts</strong><p>Use the account created with the bootstrap command. Sessions expire after 30 minutes or when the page is reloaded.</p></div>
    </section>
  </div>;
}
