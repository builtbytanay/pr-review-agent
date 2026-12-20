import React, {useEffect, useState} from 'react';

async function api(path, body) {
  const response = await fetch('/api' + path, body ? {method:'POST',
    headers:{'Content-Type':'application/json'},body:JSON.stringify(body)} : {});
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Request failed. Check the input.');
  return result;
}
export default function App(){
  const [workspace,setWorkspace]=useState(null), [payload,setPayload]=useState({});
  const [selected,setSelected]=useState(null),[draft,setDraft]=useState('');
  const [error,setError]=useState(''),[busy,setBusy]=useState(false),[live,setLive]=useState(false);
  const [doc,setDoc]=useState({title:'',text:''});
  async function refresh(){const value=await api('/workspace');setWorkspace(value);return value;}
  useEffect(()=>{refresh().then(value=>setPayload(value.sample)).catch(e=>setError(e.message));},[]);
  function select(run){setSelected(run);setDraft(run.report);}
  async function run(event){event.preventDefault();setBusy(true);setError('');setSelected(null);
    try{const result=await api('/runs',{payload,live});select(result);await refresh();}
    catch(e){setError(e.message);}finally{setBusy(false);}}
  async function decide(action){setBusy(true);setError('');try{
    await api(`/runs/${selected.id}/${action}`,{report:draft});
    const value=await refresh();select(value.runs.find(run=>run.id===selected.id));
  }catch(e){setError(e.message);}finally{setBusy(false);}}
  function download(){const url=URL.createObjectURL(new Blob([
    `# ${workspace.title}\n\nMode: ${selected.mode}\nStatus: ${selected.status}\nCreated: ${selected.created_at}\n\n${draft}`
  ],{type:'text/markdown'}));const a=document.createElement('a');a.href=url;a.download='report.md';a.click();URL.revokeObjectURL(url);}
  async function addDoc(event){event.preventDefault();setBusy(true);setError('');try{
    await api('/documents',doc);setDoc({title:'',text:''});await refresh();
  }catch(e){setError(e.message);}finally{setBusy(false);}}
  if(!workspace)return <main><h1>Opening workspace…</h1>{error&&<p role="alert">{error}</p>}</main>;
  return <div className="shell"><aside><div className="brand"><span className="logo">◈</span> AGENT WORKSPACE</div>
    <div className="side-title">{workspace.title}</div><p className="muted">MCP × LangGraph × React</p>
    <div className="side-label">RECENT RUNS</div>{workspace.runs.length===0&&<p className="muted">Your first run starts here.</p>}
    {workspace.runs.map(run=><button className={'history '+(selected?.id===run.id?'active':'')} key={run.id} onClick={()=>select(run)}>
      <strong>{String(run.payload[workspace.primary]||'Analysis').slice(0,45)}</strong><small>{run.status.replaceAll('_',' ')} · {run.mode}</small></button>)}
    <div className="side-footer">Local workspace · persistent SQLite memory<br/>Human approval before local actions</div></aside>
    <main><header><span className="eyebrow">{workspace.eyebrow}</span><span className="pill">● Local demo ready</span></header>
    <h1>{workspace.headline}</h1><p className="subtitle">{workspace.description}</p>
    <div className="steps"><span>01 Collect evidence</span><span>02 Draft findings</span><span>03 Human review</span></div>
    {error&&<div className="error" role="alert">{error}</div>}
    <div className="grid"><section className="card"><div className="card-heading"><h2>{workspace.input_title}</h2><button className="text-button" disabled={busy} onClick={()=>setPayload(workspace.sample)}>Load sample</button></div>
      <form onSubmit={run}>{workspace.fields.map(field=><label key={field.key}>{field.label}
        {field.multiline?<textarea required maxLength={field.max||50000} rows={field.rows||5} value={payload[field.key]??''}
          onChange={event=>setPayload({...payload,[field.key]:event.target.value})}/>:<input required maxLength={500} value={payload[field.key]??''}
          onChange={event=>setPayload({...payload,[field.key]:event.target.value})}/>}</label>)}
      <label className="toggle"><input type="checkbox" checked={live} onChange={e=>setLive(e.target.checked)}/>Live AI (backend API key required)</label>
      <p className="hint">{live?'Input and tool evidence will be sent to OpenAI.':'Offline mode uses deterministic rules and bundled evidence; no model calls.'}</p>
      <button className="primary" disabled={busy}>{busy?'Working through the evidence…':workspace.run_label+' →'}</button></form></section>
    <section className="card report"><div className="card-heading"><h2>Review workspace</h2>{selected&&<span className="pill">{selected.status.replaceAll('_',' ')}</span>}</div>
    {!selected?<div className="empty"><span>✧</span><h3>Evidence before action.</h3><p>Start a run to see the draft, sources and tool trace here.</p></div>:<>
      <p className="hint">{selected.mode} · {selected.duration}s · {new Date(selected.created_at).toLocaleString()}</p>
      <label>Review and edit<textarea className="draft" rows={20} value={draft} maxLength={30000} readOnly={selected.status!=='pending_review'} onChange={e=>setDraft(e.target.value)}/></label>
      <div className="actions">{selected.status==='pending_review'&&<><button className="primary" disabled={busy||!draft.trim()} onClick={()=>decide('approve')}>{workspace.approve_label}</button><button disabled={busy} onClick={()=>decide('reject')}>Reject</button></>}
        <button onClick={download}>Export .md</button></div><p className="hint">{workspace.approval_note}</p>
      <details><summary>MCP tool trace & evidence</summary><pre>{JSON.stringify({trace:selected.trace,evidence:selected.evidence},null,2)}</pre></details></>}
    </section></div>
    {workspace.documents&&<section className="card resources"><h2>Knowledge library · {workspace.documents.length} documents</h2>
      <div className="resource-grid">{workspace.documents.map(d=><details key={d.id}><summary>{d.title}</summary><p>{d.text}</p></details>)}</div>
      {workspace.allow_documents&&<form onSubmit={addDoc}><label>Document title<input required value={doc.title} maxLength={200} onChange={e=>setDoc({...doc,title:e.target.value})}/></label>
        <label>Document content<textarea required rows={4} maxLength={20000} value={doc.text} onChange={e=>setDoc({...doc,text:e.target.value})}/></label><button disabled={busy}>Add to knowledge library</button></form>}
    </section>}
    {workspace.actions.length>0&&<section className="card resources"><h2>{workspace.actions_title}</h2>{workspace.actions.map(action=><details key={action.run_id}><summary>{action.kind} · {new Date(action.created_at).toLocaleString()}</summary><pre>{action.body}</pre></details>)}</section>}
    {workspace.jobs&&<section className="card resources"><h2>Scheduled jobs</h2><pre>{JSON.stringify({jobs:workspace.jobs,executions:workspace.executions},null,2)}</pre><button disabled={busy} onClick={()=>refresh().catch(e=>setError(e.message))}>Refresh jobs</button></section>}
    <footer>{workspace.limitations}</footer></main></div>;
}
