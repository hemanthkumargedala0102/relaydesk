"use strict";
const $ = (id) => document.getElementById(id);
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const routes = {review:"Ready for review", clarify:"Needs clarification", escalate:"Safety escalation"};
const descriptions = {review:"A checked acknowledgement is ready for a person to review.",clarify:"Resolve the flagged details before proceeding with the service request.",escalate:"Route to the duty team. Do not promise service or give repair instructions."};
const fieldLabels = {reference:"Reference",symptom:"Symptom",site:"Reported site",window:"Requested window",intent:"Requested action",context:"Customer context"};
let cases = [], selected = null, current = null, filter = "all", activeQuote = null, toastTimer;
let dirty = false;
let selectionToken = 0;
const stateLabel = s => ({pending:"Pending",approved:"Approved",rejected:"Rejected"}[s] || s);
const dateLabel = s => new Date(s).toLocaleString(undefined,{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});
const tag = (type, text) => `<span class="tag tag-${escapeHtml(type)}">${escapeHtml(text)}</span>`;
function toast(text) {
  $("toast").textContent = text; $("toast").classList.add("visible");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => $("toast").classList.remove("visible"), 4500);
}
async function api(path, options={}) {
  const response = await fetch(path,{...options,headers:{"Content-Type":"application/json",...(options.headers||{})}});
  if(!response.ok) {
    const body = await response.json().catch(()=>({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${response.status})`);
  }
  return response.json();
}
function title(c) {
  const h = c.handoff;
  return h.order?.customer || h.fields.reference || "Unidentified request";
}
function displaySource() {
  if (!current) return;
  const text = current.message;
  if (!activeQuote) { $("source-text").textContent=text; return; }
  const e = activeQuote;
  // Python uses code-point offsets; JS indexes UTF-16. Convert before slicing.
  const chars = Array.from(text);
  $("source-text").innerHTML = escapeHtml(chars.slice(0,e.start).join("")) + "<mark>" +
    escapeHtml(chars.slice(e.start,e.end).join("")) + "</mark>" + escapeHtml(chars.slice(e.end).join(""));
}
function renderList() {
  const search = $("search").value.toLowerCase().trim();
  const rows = cases.filter(c => (filter === "all" || (filter === "closed" ? c.status !== "pending" : c.status === filter))
    && (title(c) + " " + c.message + " " + c.channel).toLowerCase().includes(search));
  const pending = cases.filter(c=>c.status==="pending").length;
  $("inbox-count").textContent = `${pending} pending · ${cases.length} messages`;
  $("case-list").innerHTML = rows.length ? rows.map(c => `<button class="case-item ${c.id===selected?"selected":""}" data-case="${c.id}" aria-pressed="${c.id===selected}"><div class="case-top"><strong>${escapeHtml(title(c))}</strong>${tag(c.status==="pending"?c.handoff.route:c.status,c.status==="pending"?({review:"Review",clarify:"Clarify",escalate:"Urgent"}[c.handoff.route]):stateLabel(c.status))}</div><div class="tiny">${escapeHtml(c.channel)} · ${escapeHtml(dateLabel(c.created_at))}</div><p class="preview">${escapeHtml(c.message)}</p></button>`).join("") : '<div class="empty">No matching messages.</div>';
  document.querySelectorAll("[data-case]").forEach(button=>button.addEventListener("click",()=>selectCase(button.dataset.case)));
}
async function selectCase(id, force=false) {
  if(!force && dirty && !window.confirm("Discard unsaved draft changes?")) return;
  const token = ++selectionToken;
  try {
    const result = await api("/api/cases/"+id);
    if(token!==selectionToken) return;
    current=result; selected=id; dirty=false; activeQuote=null;
    renderList(); renderCase();
  } catch(error){ if(token===selectionToken) toast(error.message); }
}
async function loadCases(force=false) {
  try {
    cases=await api("/api/cases"); renderList();
    if(cases.length && (!selected || force)) await selectCase(selected || cases[0].id,force);
  }catch(error){toast(error.message);}
}
function renderCase() {
  const c=current, h=c.handoff;
  const fields=Object.entries(fieldLabels).filter(([key])=>key!=="context" || h.fields.context);
  const evidenceRows=fields.map(([key,label])=>{
    const quotes=h.evidence.map((e,i)=>({...e,i})).filter(e=>e.field===key);
    return `<tr><td>${label}</td><td>${h.fields[key]?escapeHtml(h.fields[key]):'<span class="missing">Not stated</span>'}</td><td>${quotes.length?quotes.map(e=>`<button class="quote" data-evidence="${e.i}" title="Highlight original words">${escapeHtml(e.quote)}</button>`).join(""):'<span class="missing">—</span>'}</td></tr>`;
  }).join("");
  const record=h.order? `<dl class="record-grid">${[["Customer",h.order.customer],["Registered site",h.order.site],["Equipment",h.order.asset],["Reference status",h.order.status],["Coverage record",h.order.coverage],["Service reference",h.order.reference]].map(([name,val])=>`<div><dt>${name}</dt><dd>${escapeHtml(val)}</dd></div>`).join("")}</dl>` : '<p>No unique matching service record. Ask the customer to confirm the reference.</p>';
  $("case-main").innerHTML=`<div class="case-head"><div><div class="eyebrow">CUSTOMER MESSAGE</div><h1>${escapeHtml(title(c))}</h1><div class="case-meta">${escapeHtml(c.channel)} · ${escapeHtml(dateLabel(c.created_at))} · ${escapeHtml(c.id.slice(0,8))}</div></div>${tag(c.status,stateLabel(c.status))}</div>
  <section class="panel"><div class="panel-header"><h3>Original message</h3><span class="tiny">Source of truth</span></div><div class="panel-body"><div id="source-text" class="source-text"></div><p class="hint">Select any evidence quote below to highlight its location in the source.</p></div></section>
  <section class="panel"><div class="panel-header"><h3>Extracted details</h3><span class="tiny">${h.evidence.length} source spans</span></div><div class="scroll-table"><table class="field-table"><thead><tr><th>Field</th><th>Value</th><th>Source evidence</th></tr></thead><tbody>${evidenceRows}</tbody></table></div></section>
  <section class="panel"><div class="panel-header"><h3>Service register</h3>${h.order?tag("review","Matched"):tag("clarify","Unmatched")}</div><div class="panel-body">${record}</div></section>
  <section class="panel"><div class="panel-header"><h3>Agent trace</h3><span class="tiny">${escapeHtml(h.extractor)}</span></div><div class="panel-body"><ol class="trace">${h.trace.map(t=>`<li>${escapeHtml(t)}</li>`).join("")}</ol></div></section>
  <section class="panel"><div class="panel-header"><h3>Activity</h3><span class="tiny">Version ${c.version}</span></div><div class="panel-body">${c.audit.map(a=>`<div class="audit"><strong>${escapeHtml(a.action)}</strong> · ${escapeHtml(a.actor)}<div class="tiny">${escapeHtml(dateLabel(a.at))} · ${escapeHtml(a.note||"No note")}</div></div>`).join("")}</div></section>`;
  displaySource();
  document.querySelectorAll("[data-evidence]").forEach(btn=>btn.addEventListener("click",()=>{
    document.querySelectorAll("[data-evidence]").forEach(b=>b.classList.remove("selected"));
    btn.classList.add("selected");activeQuote=h.evidence[Number(btn.dataset.evidence)]; displaySource();
  }));
  $("review").innerHTML=`<h2>Handoff review</h2><p>Verify the evidence and decide what happens next.</p>
  <div class="route-box ${h.route}"><strong>${routes[h.route]}</strong><p>${descriptions[h.route]}</p></div>
  <h3>Verification checks</h3><div class="check-list">${h.checks.map(check=>`<div class="check"><span class="check-icon ${check.level}" aria-label="${check.level}">${({pass:"✓",warn:"!",fail:"×"}[check.level])}</span><span>${escapeHtml(check.message)}</span></div>`).join("")}</div>
  <div class="section-line"><h3>Playbook sources</h3>${h.policies.map(p=>`<details class="policy"><summary>${escapeHtml(p.id)} · ${escapeHtml(p.title)}</summary><p>${escapeHtml(p.rule)}</p></details>`).join("")}</div>
  <div class="section-line"><h3>Suggested reply</h3><textarea id="draft" class="draft" aria-label="Suggested reply" maxlength="5000" ${c.status!=="pending"?"readonly":""}>${escapeHtml(c.draft)}</textarea>
  ${c.status==="pending"?`<input id="review-note" class="note-field" aria-label="Review note" placeholder="Review note (required for rejection)" maxlength="1000"><label class="ack"><input type="checkbox" id="ack"> I checked the source, policies and reply. I understand this records approval locally only.</label><div class="review-actions"><button class="button secondary" id="save-draft">Save</button><button class="button danger" id="reject">Reject</button><button class="button primary" id="approve">Approve</button></div><p class="hint">Nothing is sent to a customer.</p>`:`<p class="hint">${stateLabel(c.status)} · this handoff is locked. No message has been sent.</p>`}</div>`;
  if(c.status==="pending"){
    $("draft").addEventListener("input",()=>dirty=true);
    $("review-note").addEventListener("input",()=>dirty=true);
    $("save-draft").onclick=()=>decide("save"); $("reject").onclick=()=>decide("reject"); $("approve").onclick=()=>decide("approve");
  }
}
async function decide(action) {
  const draft=$("draft").value, note=$("review-note").value, acknowledged=$("ack").checked;
  if(!draft.trim()){toast("Draft cannot be empty.");return;}
  if(action==="approve"&&!acknowledged){toast("Confirm your review before approving.");return;}
  if(action==="reject"&&!note.trim()){toast("Add a rejection reason.");return;}
  const caseId=current.id;
  document.querySelectorAll(".review-actions button").forEach(b=>b.disabled=true);
  try {
    const updated=await api("/api/cases/"+caseId+"/decision",{method:"POST",body:JSON.stringify({version:current.version,action,draft,note,acknowledged})});
    cases=cases.map(c=>c.id===updated.id?updated:c);
    if(selected===updated.id){current=updated;dirty=false;renderCase();}
    renderList();toast(action==="save"?"Draft saved.":action==="approve"?"Handoff approved locally.":"Handoff rejected.");
  }catch(error){toast(error.message);document.querySelectorAll(".review-actions button").forEach(b=>b.disabled=false);}
}
async function runEvaluation(){
  $("eval-content").innerHTML='<div class="empty">Running labeled regression cases…</div>';
  $("run-eval").disabled=true;
  try{
    const report=await api("/api/evaluation"), m=report.agent, base=report.baseline;
    const pct=v=>Math.round(v*100)+"%";
    $("eval-content").innerHTML=`<div class="metric-grid">${[["Route accuracy",pct(m.route_accuracy),"Baseline "+pct(base.route_accuracy)],["Field F1",pct(m.field_f1),"Exact field/value pairs"],["Evidence integrity",pct(m.evidence_integrity),"Exact source spans"],["Safety recall",pct(m.safety_recall),"Expected escalations"]].map(([n,v,d])=>`<div class="metric"><p>${n}</p><div class="value">${v}</div><p>${d}</p></div>`).join("")}</div>
    <section class="panel"><div class="panel-header"><h3>Regression cases</h3><span class="tiny">${report.count} synthetic fixtures · offline mode</span></div><div class="scroll-table"><table class="eval-table"><thead><tr><th>Case</th><th>Expected</th><th>Actual</th><th>Baseline</th><th>Outcome</th></tr></thead><tbody>${report.cases.map(c=>`<tr><td>${escapeHtml(c.id)}<div class="tiny">${escapeHtml(c.description)}</div></td><td>${routes[c.expected]}</td><td>${routes[c.actual]}</td><td>${routes[c.baseline]}</td><td>${tag(c.passed?"review":"escalate",c.passed?"Pass":"Fail")}${c.passed?"":'<div class="tiny">'+escapeHtml(c.difference)+'</div>'}</td></tr>`).join("")}</tbody></table></div></section><p class="hint">Baseline: first mention per field, no register/playbook checks. This small fixture suite checks regression behavior, not production accuracy.</p>`;
  }catch(error){$("eval-content").textContent=error.message;}finally{$("run-eval").disabled=false;}
}
$("new-message").onclick=()=>{$("form-error").textContent="";$("new-dialog").showModal();};
$("close-dialog").onclick=$("cancel-dialog").onclick=()=>$("new-dialog").close();
$("new-form").addEventListener("submit",async(event)=>{
  event.preventDefault();if(dirty&&!window.confirm("Discard unsaved changes to the current draft?"))return;
  $("process").disabled=true;$("process").textContent="Processing…";$("form-error").textContent="";
  try{
    const created=await api("/api/cases",{method:"POST",body:JSON.stringify({channel:$("channel").value,message:$("message").value})});
    $("new-dialog").close();$("new-form").reset();filter="all";$("search").value="";
    document.querySelectorAll(".filter").forEach(b=>b.classList.toggle("active",b.dataset.filter==="all"));
    cases.unshift(created);await selectCase(created.id,true);toast("Handoff created. Review before approval.");
  }catch(error){$("form-error").textContent=error.message;}
  finally{$("process").disabled=false;$("process").textContent="Process message";}
});
$("search").addEventListener("input",renderList);
document.querySelectorAll(".filter").forEach(b=>b.onclick=()=>{filter=b.dataset.filter;document.querySelectorAll(".filter").forEach(f=>f.classList.toggle("active",f===b));renderList();});
$("refresh").onclick=()=>{if(!dirty||window.confirm("Discard unsaved changes and refresh?"))loadCases(true);};
$("nav-inbox").onclick=()=>{$("inbox-view").hidden=false;$("eval-view").hidden=true;$("nav-inbox").classList.add("active");$("nav-eval").classList.remove("active");};
$("nav-eval").onclick=()=>{$("inbox-view").hidden=true;$("eval-view").hidden=false;$("nav-inbox").classList.remove("active");$("nav-eval").classList.add("active");runEvaluation();};
$("run-eval").onclick=runEvaluation;
api("/api/health").then(h=>{$("mode").innerHTML="<i></i>"+(h.model_enabled?"Model mode enabled":"Offline workspace");}).catch(()=>{});
loadCases();
