"""Dashboard web baru (spesifikasi 14). Satu halaman statis, memakai /api/v1 dengan cookie panel.
Tanpa langkah build: tidak perlu Node di server."""

DASHBOARD_HTML = r"""<!doctype html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARVE Agent</title>
<style>
:root{--bg:#0B1020;--panel:#121A2E;--panel2:#18223A;--line:#24304D;--text:#E6EAF2;--muted:#8B95AD;
--accent:#3B82F6;--accent2:#8B5CF6;--ok:#22C55E;--warn:#F59E0B;--bad:#EF4444}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--text)}
a{color:var(--accent)}button,input,select,textarea{font:inherit;color:inherit}
.app{display:flex;min-height:100vh}
nav{width:220px;background:var(--panel);border-right:1px solid var(--line);padding:16px 10px;flex-shrink:0}
nav .logo{font-weight:700;font-size:18px;padding:6px 10px 16px;background:linear-gradient(90deg,var(--accent),var(--accent2));-webkit-background-clip:text;background-clip:text;color:transparent}
nav button{display:block;width:100%;text-align:left;background:none;border:0;padding:9px 12px;border-radius:8px;cursor:pointer;color:var(--muted)}
nav button.on,nav button:hover{background:var(--panel2);color:var(--text)}
main{flex:1;min-width:0;display:flex;flex-direction:column}
header{display:flex;align-items:center;gap:12px;padding:12px 20px;border-bottom:1px solid var(--line);background:var(--panel)}
header h1{font-size:17px;margin:0;flex:1}
#content{padding:20px;flex:1;overflow:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px}
.card .k{color:var(--muted);font-size:12px}.card .v{font-size:24px;font-weight:600;margin-top:4px}
.btn{background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:7px 12px;cursor:pointer}
.btn.pri{background:linear-gradient(90deg,var(--accent),var(--accent2));border:0;color:#fff}
.btn.bad{background:var(--bad);border:0;color:#fff}.btn:disabled{opacity:.5;cursor:default}
input,select,textarea{background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:7px 10px}
table{width:100%;border-collapse:collapse;margin-top:10px}th,td{text-align:left;padding:8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:500;font-size:12px}tr.click{cursor:pointer}tr.click:hover{background:var(--panel2)}
.tools{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.empty{color:var(--muted);padding:30px;text-align:center}
.pill{display:inline-block;padding:1px 8px;border-radius:99px;font-size:12px;background:var(--panel2);border:1px solid var(--line)}
.s-completed,.s-approved,.s-ok{color:var(--ok)}.s-failed,.s-rejected,.s-cancelled{color:var(--bad)}
.s-running,.s-planning{color:var(--accent)}.s-approval_required,.s-pending,.s-review{color:var(--warn)}
.pager{display:flex;gap:8px;align-items:center;margin-top:10px;color:var(--muted)}
.split{display:grid;grid-template-columns:1fr 360px;gap:16px}
.detail{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px;white-space:pre-wrap;word-break:break-word;max-height:75vh;overflow:auto}
.chat{display:flex;flex-direction:column;height:calc(100vh - 120px)}
.msgs{flex:1;overflow:auto;display:flex;flex-direction:column;gap:8px;padding-bottom:10px}
.m{max-width:80%;padding:9px 12px;border-radius:12px;white-space:pre-wrap;word-break:break-word}
.m.user{align-self:flex-end;background:linear-gradient(90deg,var(--accent),var(--accent2));color:#fff}
.m.assistant{align-self:flex-start;background:var(--panel)}.m.ev{align-self:center;color:var(--muted);font-size:12px;background:none}
.ask{border:1px solid var(--warn);border-radius:10px;padding:10px;background:var(--panel)}
.bar{height:120px;display:flex;align-items:flex-end;gap:3px;margin-top:10px}.bar div{flex:1;background:linear-gradient(var(--accent2),var(--accent));border-radius:3px 3px 0 0;min-height:1px}
.emer{background:var(--bad);color:#fff;padding:8px 20px;font-weight:600}
#login{max-width:340px;margin:12vh auto}
@media(max-width:860px){nav{display:none}nav.open{display:block;position:fixed;z-index:5;height:100%}.split{grid-template-columns:1fr}#menu{display:inline-block!important}}
</style></head><body>
<div id="login" class="card" hidden><h2>ARVE Agent</h2><p class="k">Masuk dengan password panel.</p>
<form id="lf"><input id="pw" type="password" placeholder="Password" style="width:100%" autocomplete="current-password"><br><br>
<button class="btn pri" style="width:100%">Masuk</button><p id="lerr" class="s-failed"></p></form></div>
<div class="app" id="app" hidden>
<nav id="nav"><div class="logo">ARVE Agent</div></nav>
<main><div id="emer" class="emer" hidden></div>
<header><button id="menu" class="btn" style="display:none">☰</button><h1 id="title"></h1>
<button class="btn bad" id="stopbtn">Emergency stop</button><button class="btn" id="out">Keluar</button></header>
<div id="content"></div></main></div>
<script>
const $=s=>document.querySelector(s);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt=ts=>ts?new Date(ts*1000).toLocaleString("id-ID",{dateStyle:"short",timeStyle:"short"}):"-";
const num=n=>(n||0).toLocaleString("id-ID");
async function api(path,method="GET",body){
  const r=await fetch("/api/v1"+path,{method,credentials:"same-origin",headers:{"Content-Type":"application/json","X-Arve":"1"},body:body?JSON.stringify(body):undefined});
  if(r.status===401){showLogin();throw new Error("login")}
  const j=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(j.error||("HTTP "+r.status));
  return j}
function toast(t){alert(t)}
const PAGES=[["overview","Overview"],["chat","Chat"],["tasks","Tasks"],["agents","Agents"],["automations","Automations"],
["approvals","Approvals"],["usage","Usage"],["integrations","Koneksi"],["audit","Audit logs"],["settings","Settings"]];
let page="overview",timer=null,es=null;
function nav(){$("#nav").innerHTML='<div class="logo">ARVE Agent</div>'+PAGES.map(([k,t])=>`<button data-p="${k}" class="${k===page?"on":""}">${t}</button>`).join("");
  $("#nav").querySelectorAll("button").forEach(b=>b.onclick=()=>go(b.dataset.p))}
function go(p){page=p;location.hash=p;clearInterval(timer);if(es){es.close();es=null}nav();$("#nav").classList.remove("open");
  $("#title").textContent=PAGES.find(x=>x[0]===p)[1];$("#content").innerHTML='<div class="empty">Memuat…</div>';
  (R[p]||R.overview)().catch(e=>{if(e.message!=="login")$("#content").innerHTML=`<div class="empty s-failed">${esc(e.message)}</div>`})}
// tabel dengan pencarian, filter, halaman, dan keadaan kosong
function table(el,rows,cols,{filters=[],onRow=null,per=15}={}){
  let q="",f={},pg=0;
  function draw(){const list=rows.filter(r=>(!q||JSON.stringify(r).toLowerCase().includes(q))&&Object.entries(f).every(([k,v])=>!v||String(r[k])===v));
    const n=Math.max(1,Math.ceil(list.length/per));pg=Math.min(pg,n-1);const part=list.slice(pg*per,pg*per+per);
    el.querySelector(".tb").innerHTML=list.length?`<table><tr>${cols.map(c=>`<th>${c[1]}</th>`).join("")}</tr>${part.map((r,i)=>`<tr data-i="${rows.indexOf(r)}" class="${onRow?"click":""}">${cols.map(c=>`<td>${c[2]?c[2](r):esc(r[c[0]])}</td>`).join("")}</tr>`).join("")}</table>
      <div class="pager"><button class="btn" ${pg?"":"disabled"} data-pg="-1">‹</button>${pg+1} / ${n} · ${list.length} baris<button class="btn" ${pg<n-1?"":"disabled"} data-pg="1">›</button></div>`:'<div class="empty">Belum ada data.</div>';
    el.querySelectorAll("[data-pg]").forEach(b=>b.onclick=()=>{pg+=+b.dataset.pg;draw()});
    if(onRow)el.querySelectorAll("tr[data-i]").forEach(t=>t.onclick=()=>onRow(rows[+t.dataset.i]))}
  el.innerHTML=`<div class="tools"><input class="q" placeholder="Cari…">${filters.map(([k,label,opts])=>`<select data-f="${k}"><option value="">${label}: semua</option>${opts.map(o=>`<option>${esc(o)}</option>`).join("")}</select>`).join("")}</div><div class="tb"></div>`;
  el.querySelector(".q").oninput=e=>{q=e.target.value.toLowerCase();pg=0;draw()};
  el.querySelectorAll("select[data-f]").forEach(s=>s.onchange=()=>{f[s.dataset.f]=s.value;pg=0;draw()});
  draw()}
const st=s=>`<span class="pill s-${esc(s)}">${esc(s)}</span>`;
const STATUSES=["pending","planning","running","review","completed","approval_required","failed","cancelled"];
const R={
async overview(){const s=await api("/dashboard/summary");const h=await api("/usage/history?days=14");const y=await api("/system");
  const by=s.tasks.by_status||{},mx=Math.max(1,...h.items.map(d=>(d.in||0)+(d.out||0)));
  $("#content").innerHTML=`<div class="grid">
  <div class="card"><div class="k">Sistem</div><div class="v ${s.emergency?"s-failed":"s-ok"}">${s.emergency?"Berhenti":"Sehat"}</div><div class="k">v${esc(s.version)} · ${esc(s.model)}</div></div>
  <div class="card"><div class="k">Tugas aktif</div><div class="v">${num(s.tasks.open)}</div></div>
  <div class="card"><div class="k">Tugas selesai</div><div class="v">${num(by.completed)}</div></div>
  <div class="card"><div class="k">Persetujuan menunggu</div><div class="v ${s.approvals_pending?"s-pending":""}">${num(s.approvals_pending)}</div></div>
  <div class="card"><div class="k">Token hari ini</div><div class="v">${num(s.usage.today_total)}</div><div class="k">bulan ini ${num(s.usage.month_total)}${s.over_budget?` · <span class="s-failed">batas ${esc(s.over_budget)} lewat</span>`:""}</div></div>
  <div class="card"><div class="k">Server</div><div class="v">${y.rss_mb??"-"} MB</div><div class="k">disk ${y.disk_used_pct}% terpakai · DB ${y.db_mb} MB${y.load?" · beban "+y.load[0]:""}</div></div>
  <div class="card"><div class="k">Otomasi aktif</div><div class="v">${num(s.workflows_active)}</div><div class="k">${s.busy?"agent sedang bekerja":"agent siaga"}</div></div></div>
  <div class="card" style="margin-top:12px"><div class="k">Pemakaian token 14 hari</div><div class="bar">${h.items.map(d=>`<div title="${esc(d.day)}: ${num((d.in||0)+(d.out||0))}" style="height:${100*((d.in||0)+(d.out||0))/mx}%"></div>`).join("")||'<span class="k">Belum ada pemakaian.</span>'}</div></div>
  <div class="card" style="margin-top:12px"><div class="k">Aktivitas terbaru</div>${(s.notices||[]).slice().reverse().map(n=>`<div style="padding:6px 0;border-bottom:1px solid var(--line)"><span class="k">${esc(n.t)}</span> ${esc(n.text.split("\n")[0])}</div>`).join("")||'<div class="empty">Belum ada aktivitas.</div>'}</div>`;
  timer=setInterval(()=>page==="overview"&&R.overview().catch(()=>{}),15000)},
async chat(){const c=await api("/conversations");let cid=null;
  $("#content").innerHTML=`<div class="split"><div class="chat"><div class="msgs" id="msgs"><div class="empty">Mulai percakapan baru, atau pilih di kanan.</div></div>
  <form id="cf" class="tools"><select id="mode"><option value="agent">Agent</option><option value="ceo">CEO</option></select>
  <textarea id="txt" rows="2" style="flex:1" placeholder="Tulis pesan… (Ctrl+Enter kirim)"></textarea><button class="btn pri" id="send">Kirim</button></form></div>
  <div><button class="btn" id="newc">+ Percakapan baru</button><div id="convs"></div></div></div>`;
  const box=$("#msgs");
  const add=(role,text)=>{if(box.querySelector(".empty"))box.innerHTML="";const d=document.createElement("div");d.className="m "+role;d.textContent=text;box.appendChild(d);box.scrollTop=1e9;return d};
  async function open(id){cid=id;box.innerHTML="";const m=await api(`/conversations/${id}/messages`);m.items.forEach(x=>add(x.role,x.content));if(!m.items.length)box.innerHTML='<div class="empty">Kosong.</div>'}
  table($("#convs"),c.items,[["title","Percakapan"],["updated_ts","Terakhir",r=>fmt(r.updated_ts)]],{onRow:r=>open(r.id),per:10});
  $("#newc").onclick=()=>{cid=null;box.innerHTML='<div class="empty">Percakapan baru.</div>'};
  $("#txt").onkeydown=e=>{if(e.key==="Enter"&&e.ctrlKey)$("#cf").requestSubmit()};
  $("#cf").onsubmit=async e=>{e.preventDefault();const t=$("#txt").value.trim();if(!t)return;$("#send").disabled=true;
    try{const r=await api("/chat","POST",{text:t,conversation_id:cid,mode:$("#mode").value});cid=r.conversation_id;$("#txt").value="";add("user",t);
      let ans=null;es=new EventSource(r.stream);
      es.addEventListener("assistant.delta",ev=>{const d=JSON.parse(ev.data);(ans=ans||add("assistant","")).textContent=d.text;box.scrollTop=1e9});
      es.addEventListener("tool.result",ev=>{const d=JSON.parse(ev.data);add("ev","🔧 "+(d.role?d.role+" › ":"")+d.tool)});
      es.addEventListener("agent.started",ev=>add("ev","▶ "+JSON.parse(ev.data).agent+" mulai"));
      es.addEventListener("agent.completed",ev=>add("ev","✓ "+JSON.parse(ev.data).agent+" selesai"));
      es.addEventListener("approval.required",ev=>{const d=JSON.parse(ev.data);const a=add("ev","");a.className="ask";
        a.innerHTML=`<b>Butuh izin</b><div style="white-space:pre-wrap">${esc(d.what)}</div><br><button class="btn pri" data-ok="y">Izinkan</button> <button class="btn" data-ok="n">Tolak</button>`;
        a.querySelectorAll("button").forEach(b=>b.onclick=async()=>{await api(`/chat/${d.task_id}/confirm`,"POST",{id:d.id,ok:b.dataset.ok}).catch(x=>toast(x.message));a.innerHTML=b.dataset.ok==="y"?"✅ diizinkan":"❌ ditolak"})});
      es.addEventListener("task.completed",ev=>{const d=JSON.parse(ev.data);(ans=ans||add("assistant","")).textContent=d.text;es.close();es=null;$("#send").disabled=false});
      es.addEventListener("task.failed",ev=>{add("assistant","⚠️ "+JSON.parse(ev.data).error);es.close();es=null;$("#send").disabled=false});
      es.onerror=()=>{if(es&&es.readyState===2){es=null;$("#send").disabled=false}};
    }catch(x){toast(x.message);$("#send").disabled=false}}},
async tasks(){const t=await api("/tasks?limit=500");
  $("#content").innerHTML='<div class="split"><div id="tt"></div><div class="detail" id="td">Pilih tugas untuk melihat detail.</div></div>';
  table($("#tt"),t.items,[["id","#"],["title","Judul"],["owner","Pemilik"],["status","Status",r=>st(r.status)],["updated_ts","Diubah",r=>fmt(r.updated_ts)]],
   {filters:[["status","Status",STATUSES],["owner","Pemilik",[...new Set(t.items.map(x=>x.owner))]]],onRow:async r=>{const d=await api("/tasks/"+r.id);
    $("#td").innerHTML=`<b>#${d.id} ${esc(d.title)}</b>\n${st(d.status)} · ${esc(d.owner)}\n\n${esc(d.detail)}\n\n<b>Hasil</b>\n${esc(d.result||"-")}\n\n<b>Token</b> ${num(d.usage.tokens_in)} masuk · ${num(d.usage.tokens_out)} keluar\n\n<b>Riwayat</b>\n${d.events.map(e=>`${fmt(e.ts)} ${esc(e.kind)} ${esc(JSON.stringify(e.data))}`).join("\n")}\n\n`+
    (["pending","planning","running","approval_required","review"].includes(d.status)?`<button class="btn bad" id="cx">Batalkan</button>`:"");
    if($("#cx"))$("#cx").onclick=async()=>{await api(`/tasks/${d.id}/cancel`,"POST",{});go("tasks")}}})},
async agents(){const a=await api("/agents");
  $("#content").innerHTML='<div class="split"><div id="at"></div><div class="detail" id="ad">Pilih divisi.</div></div>';
  table($("#at"),a.items,[["id","Divisi"],["title","Nama"],["model","Model",r=>esc(r.model||"utama")]],{onRow:async r=>{const d=await api("/agents/"+encodeURIComponent(r.id));
    $("#ad").innerHTML=`<b>${esc(d.title)}</b><br><textarea id="atx" rows="18" style="width:100%">${esc(d.text)}</textarea><br><button class="btn pri" id="asv">Simpan</button>`;
    $("#asv").onclick=async()=>{await api("/agents/"+encodeURIComponent(r.id),"PATCH",{text:$("#atx").value}).then(()=>toast("Tersimpan")).catch(x=>toast(x.message))}}});
  if(!a.items.length)$("#at").innerHTML='<div class="empty">Mode perusahaan belum aktif (ARVE_COMPANY=1).</div>'},
async automations(){const w=await api("/workflows");
  $("#content").innerHTML=`<form id="wf" class="card tools"><input id="ws" placeholder="Jadwal, mis. daily 07:00" required><input id="wp" placeholder="Perintah" style="flex:1" required><button class="btn pri">Tambah</button></form><div id="wt"></div>`;
  table($("#wt"),w.items,[["id","#"],["schedule","Jadwal"],["prompt","Perintah",r=>esc((r.prompt||r.kind).slice(0,90))],["model","Model",r=>esc(r.model||"utama")],["next_ts","Berikutnya",r=>fmt(r.next_ts)],
    ["enabled","Aktif",r=>`<input type="checkbox" data-w="${r.id}" ${r.enabled?"checked":""}>`],["run","",r=>`<button class="btn" data-run="${r.id}">Jalankan</button>`]],{filters:[["kind","Jenis",["prompt","company"]]]});
  $("#wt").onclick=async e=>{const t=e.target;if(t.dataset.w)await api("/workflows/"+t.dataset.w,"PATCH",{enabled:t.checked}).catch(x=>toast(x.message));
    if(t.dataset.run)await api(`/workflows/${t.dataset.run}/run`,"POST",{}).then(()=>toast("Dijalankan")).catch(x=>toast(x.message))};
  $("#wf").onsubmit=async e=>{e.preventDefault();await api("/workflows","POST",{schedule:$("#ws").value,prompt:$("#wp").value}).then(()=>go("automations")).catch(x=>toast(x.message))}},
async approvals(){const a=await api("/approvals?limit=500");
  $("#content").innerHTML='<div class="split"><div id="pt"></div><div class="detail" id="pd">Pilih permintaan.</div></div>';
  table($("#pt"),a.items,[["id","#"],["role","Divisi"],["tool","Aksi"],["status","Status",r=>st(r.status)],["created","Dibuat"]],{filters:[["status","Status",["pending","approved","rejected","expired","running"]]],
   onRow:r=>{$("#pd").innerHTML=`<b>#${r.id} ${esc(r.tool)}</b> ${st(r.status)}\n\n${esc(r.why)}\n\n${esc(r.preview||r.args)}\n\n${esc(r.result||"")}\n`+(r.status==="pending"?`<button class="btn pri" data-d="approve">Setujui</button> <button class="btn" data-d="reject">Tolak</button>`:"");
    $("#pd").querySelectorAll("[data-d]").forEach(b=>b.onclick=async()=>{await api(`/approvals/${r.id}/decision`,"POST",{decision:b.dataset.d}).then(x=>toast(x.result||"OK")).catch(x=>toast(x.message));go("approvals")})}})},
async usage(){const s=await api("/usage/summary"),h=await api("/usage/history?days=60");const mx=Math.max(1,...h.items.map(d=>(d.in||0)+(d.out||0)));
  $("#content").innerHTML=`<div class="grid"><div class="card"><div class="k">Hari ini</div><div class="v">${num(s.today_total)}</div><div class="k">batas ${s.limits.daily_tokens?num(s.limits.daily_tokens):"tanpa batas"}</div></div>
  <div class="card"><div class="k">Bulan ini</div><div class="v">${num(s.month_total)}</div><div class="k">batas ${s.limits.monthly_tokens?num(s.limits.monthly_tokens):"tanpa batas"}</div></div>
  <div class="card"><div class="k">Panggilan bulan ini</div><div class="v">${num(s.month.calls)}</div></div></div>
  <div class="card" style="margin-top:12px"><div class="k">60 hari</div><div class="bar">${h.items.map(d=>`<div title="${esc(d.day)}: ${num((d.in||0)+(d.out||0))}" style="height:${100*((d.in||0)+(d.out||0))/mx}%"></div>`).join("")}</div></div><div id="um"></div>`;
  table($("#um"),s.by_model||[],[["model","Model"],["provider","Provider"],["tokens_in","Masuk",r=>num(r.tokens_in)],["tokens_out","Keluar",r=>num(r.tokens_out)],["calls","Panggilan",r=>num(r.calls)]])},
async integrations(){const [c,t]=await Promise.all([api("/connections"),api("/connections/templates")]);
  $("#content").innerHTML=`<p class="k">Koneksi berjalan di server. Mulai kosong; tambah sendiri server MCP (mis. GitHub) atau laporan ARVEPoS/ARVEMART. Aksi yang mengubah sesuatu tetap minta izin.</p>
  <form id="cfm" class="tools"><select id="ct">${t.items.map(x=>`<option value="${esc(x.id)}">${esc(x.title)}</option>`).join("")}</select>
  <input id="cn" placeholder="nama (huruf kecil)" size="12"><input id="cu" placeholder="URL" size="34"><input id="ck" type="password" placeholder="token" size="18" autocomplete="off">
  <button class="btn pri">Tambah</button></form><p class="k" id="ch"></p><div id="it"></div><div class="detail" id="ir" style="margin-top:12px" hidden></div>`;
  const tp=()=>t.items.find(x=>x.id===$("#ct").value),fill=()=>{const x=tp();$("#cu").value=x.url||"";$("#cn").value=x.type==="report"?x.id:(x.id==="mcp"?"":x.id);
    $("#cn").disabled=x.type==="report";$("#ck").placeholder=x.token_hint||"token";$("#ch").textContent=x.help||""};$("#ct").onchange=fill;fill();
  $("#cfm").onsubmit=async e=>{e.preventDefault();const x=tp();
    try{const r=await api("/connections","POST",{type:x.type,name:$("#cn").value,source:x.id,url:$("#cu").value,token:$("#ck").value,title:x.type==="mcp"&&x.id!=="mcp"?x.title:""});
      toast(r.info);go("integrations")}catch(err){toast(err.message)}};
  table($("#it"),c.items,[["title","Koneksi"],["type","Jenis",r=>r.type==="mcp"?"MCP":"Laporan"],
    ["status","Status",r=>r.status==="ok"?'<span class="s-ok">tersambung</span>':r.status==="off"?'<span class="k">mati</span>':`<span class="s-failed">${esc(r.error||"gagal")}</span>`],
    ["tools","Tool",r=>r.type==="mcp"?`${r.tools}${r.tools_off?` (${r.tools_off} mati)`:""}`:Object.entries(r.reports).map(([x,d])=>`<button class="btn" data-s="${esc(r.id)}" data-r="${esc(x)}">${esc(d)}</button>`).join(" ")],
    ["id","Aksi",r=>(r.type==="mcp"?`<button class="btn" data-tl="${esc(r.id)}">Atur tool</button> <button class="btn" data-on="${esc(r.id)}" data-v="${r.enabled?0:1}">${r.enabled?"Matikan":"Nyalakan"}</button> `:"")+`<button class="btn bad" data-rm="${esc(r.id)}">Hapus</button>`]],{per:20});
  $("#it").onclick=async e=>{const b=e.target.closest("button");if(!b)return;const d=b.dataset;
    try{if(d.r){$("#ir").hidden=false;$("#ir").textContent="Memuat…";$("#ir").textContent=JSON.stringify(await api(`/reports/${d.s}/${d.r}`),null,2);return}
      if(d.rm){if(confirm(`Hapus koneksi ${d.rm}? Token-nya ikut dihapus dari server.`)){await api(`/connections/${d.rm}`,"DELETE");go("integrations")}return}
      if(d.on){await api(`/connections/${d.on}`,"PATCH",{enabled:d.v==="1"});go("integrations");return}
      if(d.tl){const r=await api(`/connections/${d.tl}/tools`);$("#ir").hidden=false;
        $("#ir").innerHTML=`<b>Tool ${esc(d.tl)}</b> <span class="k">(baca = tanpa izin; ubah = selalu minta izin)</span><br>`+(r.items.length?r.items.map(x=>`<label style="display:block;margin:4px 0"><input type="checkbox" data-c="${esc(d.tl)}" data-t="${esc(x.name)}" ${x.enabled?"checked":""}> ${esc(x.name)} <span class="k">${x.readonly?"baca":"ubah"} · ${esc(x.description).slice(0,120)}</span></label>`).join(""):'<span class="k">Belum ada tool (koneksi mati atau gagal).</span>');
        $("#ir").onchange=async ev=>{const cb=ev.target;try{await api(`/connections/${cb.dataset.c}/tools`,"PATCH",{tool:cb.dataset.t,enabled:cb.checked})}catch(err){toast(err.message);cb.checked=!cb.checked}}}}
    catch(err){toast(err.message)}}},
async audit(){const a=await api("/audit?limit=500");
  $("#content").innerHTML='<div id="lt"></div>';
  table($("#lt"),a.items,[["ts","Waktu",r=>fmt(r.ts)],["actor","Oleh"],["action","Aksi"],["target","Target"],["detail","Detail",r=>esc(JSON.stringify(r.detail)).slice(0,200)]],
   {filters:[["action","Aksi",[...new Set(a.items.map(x=>x.action))]]],per:25})},
async settings(){const s=await api("/settings"),t=await api("/auth/tokens");
  $("#content").innerHTML=`<div class="card"><div class="k">Model</div><div>${esc(s.provider)} / ${esc(s.model)} · mode izin ${esc(s.approval_mode)}</div>
  <div class="k" style="margin-top:8px">Routing</div><div>${Object.entries(s.routing.workloads).map(([k,v])=>`${esc(k)}: ${esc(v)}`).join(" · ")}</div></div>
  <form id="sf" class="card" style="margin-top:12px">${Object.entries(s.editable).map(([k,v])=>`<label class="k">${esc(k)}</label><br><input name="${esc(k)}" value="${esc(v)}" style="width:100%;margin-bottom:8px">`).join("")}<button class="btn pri">Simpan</button></form>
  <div class="card" style="margin-top:12px"><div class="k">Perangkat yang login (token API)</div><div id="tk"></div></div>`;
  $("#sf").onsubmit=async e=>{e.preventDefault();const b={};new FormData($("#sf")).forEach((v,k)=>{if(v!==s.editable[k])b[k]=v});if(!Object.keys(b).length)return toast("Tidak ada yang berubah");await api("/settings","PATCH",b).then(()=>toast("Tersimpan")).catch(x=>toast(x.message))};
  table($("#tk"),t.items,[["label","Perangkat"],["created_ts","Dibuat",r=>fmt(r.created_ts)],["last_used_ts","Terakhir",r=>fmt(r.last_used_ts)],["x","",r=>`<button class="btn" data-t="${r.id}">Cabut</button>`]]);
  $("#tk").onclick=async e=>{if(e.target.dataset.t){await api("/auth/tokens/"+e.target.dataset.t,"DELETE").catch(x=>toast(x.message));go("settings")}}}};
async function emer(){try{const e=await api("/emergency");$("#emer").hidden=!e.active;$("#emer").textContent=e.active?`EMERGENCY STOP AKTIF${e.state.reason?": "+e.state.reason:""}`:"";
  $("#stopbtn").textContent=e.active?"Lanjutkan agent":"Emergency stop";$("#stopbtn").className="btn "+(e.active?"pri":"bad");$("#stopbtn").dataset.on=e.active?"1":""}catch(x){}}
$("#stopbtn").onclick=async()=>{const on=!$("#stopbtn").dataset.on;let reason="";if(on){reason=prompt("Alasan emergency stop (boleh kosong):");if(reason===null)return}
  await api("/emergency","POST",{active:on,reason}).catch(x=>toast(x.message));emer()};
$("#out").onclick=async()=>{await fetch("/api/logout",{method:"POST",headers:{"X-Arve":"1"}});showLogin()};
$("#menu").onclick=()=>$("#nav").classList.toggle("open");
function showLogin(){$("#app").hidden=true;$("#login").hidden=false;clearInterval(timer)}
$("#lf").onsubmit=async e=>{e.preventDefault();const r=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json","X-Arve":"1"},body:JSON.stringify({password:$("#pw").value})});
  if(r.ok){$("#pw").value="";start()}else $("#lerr").textContent=(await r.json().catch(()=>({}))).error||"Gagal masuk"};
async function start(){try{await api("/me")}catch(e){return}$("#login").hidden=true;$("#app").hidden=false;emer();setInterval(emer,20000);
  go(PAGES.some(p=>p[0]===location.hash.slice(1))?location.hash.slice(1):"overview")}
start();
</script></body></html>"""
