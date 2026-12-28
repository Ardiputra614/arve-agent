"""Dashboard web ARVE Agent (spesifikasi 14). Satu-satunya panel web: alamat / diarahkan ke /dashboard.
Satu halaman statis tanpa langkah build (tidak perlu Node di server). Memakai /api/v1 dan API panel /api/*
dengan cookie panel + header X-Arve (anti-CSRF)."""
import base64
import hashlib

DASHBOARD_HTML = r"""<!doctype html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARVE Agent</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='24' fill='%230A0F1E'/%3E%3Cpath d='M28 80 50 22 72 80' fill='none' stroke='%236A6CF6' stroke-width='11' stroke-linecap='round' stroke-linejoin='round'/%3E%3Cpath d='M41 49l7 5-7 5M52 62h8' fill='none' stroke='%23fff' stroke-width='5' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
<style>
[hidden]{display:none!important}
:root{--bg:#0A0F1E;--panel:#111830;--panel2:#172038;--hover:#1C2744;--line:#222D4A;--line2:#2C3A5E;--text:#E7EBF4;--muted:#8A94AE;--dim:#5F6A86;
--accent:#4F7BF7;--accent2:#7C6CF6;--grad:linear-gradient(135deg,#4F7BF7,#7C6CF6);--ok:#22C55E;--warn:#F59E0B;--bad:#EF4444;--r:12px}
*{box-sizing:border-box}html,body{height:100%}
body{margin:0;font:14px/1.5 Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--text);-webkit-font-smoothing:antialiased}
a{color:var(--accent)}button,input,select,textarea{font:inherit;color:inherit}code{font:12.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#C7D2FE}
::-webkit-scrollbar{width:10px;height:10px}::-webkit-scrollbar-thumb{background:var(--line2);border-radius:10px;border:2px solid var(--bg)}
.app{display:flex;min-height:100vh}
nav{width:244px;background:var(--panel);border-right:1px solid var(--line);padding:18px 12px;flex-shrink:0;position:sticky;top:0;height:100vh;overflow:auto;display:flex;flex-direction:column}
.brand{display:flex;align-items:center;gap:10px;padding:2px 10px 18px}
.brand b{font-size:16px;letter-spacing:.2px}.brand small{display:block;color:var(--dim);font-size:11px;font-weight:500}
.use{color:var(--muted);font-size:12px;padding:12px 12px 0}
.hh{display:flex;align-items:center;justify-content:space-between;color:var(--muted);font-size:12px;padding:16px 4px 6px 12px}
nav #hq{width:100%;padding:5px 10px;font-size:12px;margin-bottom:4px}
nav button.h{display:block;width:100%;text-align:left;background:none;border:0;padding:6px 12px;border-radius:8px;cursor:pointer;color:var(--muted);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex-shrink:0}
nav button.h:hover{background:var(--hover);color:var(--text)}nav button.h.on{background:var(--panel2);color:var(--text)}
nav button.it{display:flex;align-items:center;gap:10px;width:100%;text-align:left;background:none;border:0;padding:8px 12px;border-radius:9px;cursor:pointer;color:var(--muted);font-weight:500}
nav button.it svg{width:17px;height:17px;flex-shrink:0;opacity:.85}
#navit{flex-shrink:0}#hist{display:flex;flex-direction:column}nav button.it{min-height:42px;font-weight:600}
nav button.it:hover{background:var(--hover);color:var(--text)}
nav button.it.on{background:var(--panel2);color:var(--text);box-shadow:inset 3px 0 0 var(--accent)}
nav .badge{margin-left:auto;background:var(--warn);color:#111;border-radius:99px;font-size:11px;font-weight:700;padding:0 7px}
nav .foot{margin-top:auto;flex-shrink:0;padding:14px 12px 0;color:var(--dim);font-size:12px}
main{flex:1;min-width:0;display:flex;flex-direction:column}
header{display:flex;align-items:center;gap:12px;padding:14px 28px;border-bottom:1px solid var(--line);background:rgba(10,15,30,.88);backdrop-filter:blur(8px);position:sticky;top:0;z-index:3}
header h1{font-size:18px;font-weight:650;margin:0;white-space:nowrap}
header .sub{color:var(--muted);font-size:13px;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chip{display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:99px;font-size:12px;background:var(--panel2);border:1px solid var(--line);color:var(--muted);white-space:nowrap;max-width:260px;overflow:hidden;text-overflow:ellipsis}
.dot{width:7px;height:7px;border-radius:50%;background:var(--ok);flex-shrink:0}.dot.bad{background:var(--bad)}
#content{padding:24px 28px 40px;flex:1;max-width:1440px;width:100%}
#subnav{display:flex;align-items:center;gap:8px;padding:12px 28px 0;max-width:1440px}#subnav .tabs{flex:1;margin:0}
.home{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:18px;align-items:start}
.home>*{min-width:0}.side{max-height:calc(100vh - 150px);overflow:auto}
.pane{display:flex;flex-direction:column;gap:8px}.pane h4{margin:10px 4px 0;font-size:13px;color:var(--muted);font-weight:600}
.tc{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px 14px;display:flex;flex-direction:column;gap:8px;text-align:left;width:100%}
.tc.go{cursor:pointer}.tc.go:hover{background:var(--hover)}.tc .t{white-space:pre-wrap;word-break:break-word;max-height:9em;overflow:auto}
.tc .tools .btn{flex:1;justify-content:center;white-space:normal}.tc .tools input{flex:1;min-width:0}
.prog{height:6px;border-radius:3px;background:var(--panel2);overflow:hidden}.prog div{height:6px;background:var(--accent)}
.setup{display:flex;flex-direction:column;gap:8px;max-width:640px}
.sli{display:flex;align-items:center;gap:14px;min-height:62px;width:100%;text-align:left;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:8px 14px;cursor:pointer}
.sli:hover{background:var(--hover)}.sli>svg{width:22px;height:22px;flex-shrink:0;color:#8FB4FF}.sli div{flex:1;min-width:0}.sli b{display:block;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:18px}
.card+.card,.grid+.card,.card+.grid{margin-top:16px}
.card h3{margin:0 0 4px;font-size:15px;font-weight:600}.card .hint{color:var(--muted);font-size:13px;margin:0 0 12px}
.stat .k{color:var(--muted);font-size:12px;font-weight:500}.stat .v{font-size:26px;font-weight:650;margin-top:6px;letter-spacing:-.3px}
.stat .f{color:var(--dim);font-size:12px;margin-top:2px}
.k{color:var(--muted);font-size:12px}
.btn{display:inline-flex;align-items:center;gap:6px;background:var(--panel2);border:1px solid var(--line2);border-radius:9px;padding:7px 14px;cursor:pointer;font-weight:500;white-space:nowrap;text-decoration:none;color:var(--text)}
.btn:hover{background:var(--hover)}.btn.pri{background:var(--grad);border-color:transparent;color:#fff}.btn.pri:hover{filter:brightness(1.08)}
.btn.bad{background:transparent;border-color:rgba(239,68,68,.5);color:#F87171}.btn.bad:hover{background:rgba(239,68,68,.12)}
.btn.sm{padding:4px 10px;font-size:12px}.btn:disabled{opacity:.5;cursor:default}.btn svg{width:16px;height:16px}
input,select,textarea{background:var(--bg);border:1px solid var(--line2);border-radius:9px;padding:8px 11px;outline:none}
input:focus,select:focus,textarea:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(79,123,247,.18)}
textarea.code,pre{font:12.5px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
textarea.code{width:100%;min-height:340px;resize:vertical}
pre{margin:0;white-space:pre-wrap;word-break:break-word;background:var(--bg);border:1px solid var(--line);border-radius:9px;padding:12px;max-height:65vh;overflow:auto}
label.ck{display:inline-flex;align-items:center;gap:6px;color:var(--muted)}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--dim);font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.06em;background:var(--panel2)}
tr.click{cursor:pointer}tr.click:hover td{background:var(--hover)}tr.sel td{background:var(--panel2)}
.tbwrap{overflow:auto;border:1px solid var(--line);border-radius:10px;margin-top:12px}.tbwrap tr:last-child td{border-bottom:0}
.tools{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.tools .q{min-width:220px}
.empty{color:var(--muted);padding:36px;text-align:center}
.pill{display:inline-block;padding:1px 9px;border-radius:99px;font-size:12px;font-weight:500;background:var(--panel2);border:1px solid var(--line2)}
.s-completed,.s-approved,.s-ok{color:var(--ok)}.s-failed,.s-rejected,.s-cancelled,.s-expired{color:#F87171}
.s-running,.s-planning{color:#7FA1FF}.s-approval_required,.s-pending,.s-review{color:var(--warn)}
.pager{display:flex;gap:8px;align-items:center;justify-content:flex-end;margin-top:10px;color:var(--muted);font-size:12px}
.split{display:grid;grid-template-columns:minmax(0,1fr) 400px;gap:18px;align-items:start}
.detail{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:18px;white-space:pre-wrap;word-break:break-word;max-height:calc(100vh - 140px);overflow:auto;position:sticky;top:84px}
.detail .ph{color:var(--muted)}
.tabs{display:flex;gap:4px;border-bottom:1px solid var(--line);margin-bottom:16px;overflow:auto}
.tabs button{background:none;border:0;padding:9px 14px;color:var(--muted);cursor:pointer;font-weight:500;border-bottom:2px solid transparent;margin-bottom:-1px;white-space:nowrap}
.tabs button.on{color:var(--text);border-bottom-color:var(--accent)}
.chat{display:flex;flex-direction:column;height:calc(100vh - 150px)}
.topics{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}.topics .btn.on{border-color:var(--accent);background:var(--hover)}.tnote{display:flex;gap:8px;align-items:center;font-size:12px;color:var(--muted);margin:0 0 6px}.tnote span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.msgs{flex:1;overflow:auto;display:flex;flex-direction:column;gap:10px;padding:4px 4px 12px}
.m{max-width:78%;padding:10px 14px;border-radius:14px;white-space:pre-wrap;word-break:break-word}
.m.user{align-self:flex-end;background:var(--grad);color:#fff;border-bottom-right-radius:4px}
.m.assistant{align-self:flex-start;background:var(--panel);border:1px solid var(--line);border-bottom-left-radius:4px}
.m.ev{align-self:center;color:var(--muted);font-size:12px;background:none;padding:2px}
.m .files{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;white-space:normal}
.att{display:inline-flex;align-items:center;gap:8px;padding:6px 10px;border-radius:10px;background:rgba(0,0,0,.22);border:1px solid rgba(255,255,255,.14);color:inherit;text-decoration:none;font-size:12.5px;max-width:280px}
.att span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.att small{opacity:.7;white-space:nowrap}
.att img{width:36px;height:36px;object-fit:cover;border-radius:6px}
.free{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:6px 10px;border-radius:10px;font-size:13px}.free.on{background:rgba(245,158,11,.12);border:1px solid rgba(245,158,11,.5)}
.ask{border:1px solid rgba(245,158,11,.5);border-radius:12px;padding:12px;background:rgba(245,158,11,.07);align-self:stretch}
.bgbar{display:flex;flex-direction:column;gap:6px;margin-bottom:8px}.bgbar .bgi{display:flex;align-items:center;gap:8px;background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:6px 10px;font-size:13px}.bgbar .bgi span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.composer{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:8px}
.composer.drag{border-color:var(--accent);box-shadow:0 0 0 3px rgba(79,123,247,.18)}
.composer .rowc{display:flex;gap:8px;align-items:flex-end}
.composer textarea{flex:1;min-width:0;border:0;background:none;resize:none;box-shadow:none}
.pend{display:flex;flex-wrap:wrap;gap:6px;padding:2px 2px 8px}.pend:empty{display:none}
.pend .att{background:var(--panel2);border-color:var(--line2)}.pend .att button{background:none;border:0;color:var(--muted);cursor:pointer;padding:0 2px;font-size:15px}
.bar{height:140px;display:flex;align-items:flex-end;gap:4px;margin-top:14px}.bar div{flex:1;background:var(--grad);border-radius:4px 4px 0 0;min-height:2px;opacity:.9}.bar div:hover{opacity:1}
.feed div{padding:9px 0;border-bottom:1px solid var(--line)}.feed div:last-child{border:0}
.banner{display:flex;align-items:center;gap:12px;padding:12px 16px;border-radius:var(--r);border:1px solid rgba(79,123,247,.45);background:rgba(79,123,247,.08);margin-bottom:16px}
.banner p{margin:0;flex:1}
.emer{background:var(--bad);color:#fff;padding:9px 28px;font-weight:600;display:flex;align-items:center;gap:12px;flex-wrap:wrap}.emer span{flex:1}.emer .btn{background:#fff;color:#111;border-color:transparent}
.row{display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap}
.list .li{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 12px;border-bottom:1px solid var(--line);cursor:pointer;border-radius:8px}
.list .li:hover{background:var(--hover)}.list .li.on{background:var(--panel2)}
#toast{position:fixed;right:20px;bottom:20px;display:flex;flex-direction:column;gap:8px;z-index:9}
#toast div{background:var(--panel2);border:1px solid var(--line2);border-left:3px solid var(--accent);padding:10px 14px;border-radius:10px;max-width:380px;box-shadow:0 8px 24px rgba(0,0,0,.35);white-space:pre-wrap}
#toast div.err{border-left-color:var(--bad)}
#login{min-height:100vh;display:grid;place-items:center;padding:20px}
#login .card{width:100%;max-width:380px;padding:28px}#login input{width:100%}
@media(max-width:1180px){.home{grid-template-columns:minmax(0,1fr)}.side{display:none}}
.split>*{min-width:0}.detail{scroll-margin-top:80px}
#shade{position:fixed;inset:0;z-index:7;background:rgba(0,0,0,.6);display:flex;justify-content:flex-end;align-items:flex-start;padding:12px}
@media(max-width:980px){.split{grid-template-columns:minmax(0,1fr)}.detail{position:static;max-height:none}th,td{padding:9px 8px}
 .split .detail{display:none}.split .detail.open{display:block;position:fixed;left:0;right:0;bottom:0;top:auto;max-height:78vh;overflow:auto;z-index:8;border-radius:16px 16px 0 0;border-color:var(--line2)}}
#navx{display:none;margin-left:auto}#navbg{display:none;position:fixed;inset:0;z-index:5;background:rgba(0,0,0,.6)}
@media(max-width:860px){#navx{display:inline-flex}#navbg.on{display:block}nav{display:none;position:fixed;z-index:6;box-shadow:0 0 40px rgba(0,0,0,.5)}nav.open{display:flex}#menu{display:inline-flex!important}
 #content{padding:16px}#subnav{padding:10px 16px 0}header{padding:12px 16px}header .sub,#mchip{display:none}.m{max-width:92%}}
</style></head><body>
<div id="login" hidden><div class="card"><div class="brand" style="padding:0 0 18px"><span id="lg1"></span><div><b>ARVE Agent</b><small>Dashboard pemilik</small></div></div>
<form id="lf"><label class="k">Password panel</label><input id="pw" type="password" autocomplete="current-password" style="margin:6px 0 14px">
<div id="otpbox" hidden><label class="k">Kode autentikator (6 angka)</label><input id="otp" inputmode="numeric" autocomplete="one-time-code" maxlength="7" style="margin:6px 0 14px"></div>
<button class="btn pri" style="width:100%;justify-content:center">Masuk</button><p id="lerr" class="s-failed" style="margin:10px 0 0"></p></form></div></div>
<div class="app" id="app" hidden>
<nav id="nav"></nav><div id="navbg"></div>
<main><div id="emer" class="emer" hidden></div>
<header><button id="menu" class="btn" style="display:none" aria-label="Menu">☰</button><h1 id="title"></h1><span class="sub" id="sub"></span>
<span class="chip" id="mchip"></span></header>
<div id="subnav" hidden></div><div id="content"></div></main></div><div id="shade" hidden><button type="button" class="btn">✕ Tutup</button></div><div id="toast"></div>
<script>
const $=s=>document.querySelector(s);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt=ts=>ts?new Date(ts*1000).toLocaleString("id-ID",{dateStyle:"short",timeStyle:"short"}):"-";
const num=n=>(n||0).toLocaleString("id-ID");
const size=b=>b>=1048576?(b/1048576).toFixed(1)+" MB":b>=1024?Math.round(b/1024)+" KB":(b||0)+" B";
const LOGO=(n=30)=>`<svg width="${n}" height="${n}" viewBox="0 0 100 100" aria-hidden="true"><defs><linearGradient id="lgA" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#4F7BF7"/><stop offset="1" stop-color="#7C6CF6"/></linearGradient></defs><rect x="1" y="1" width="98" height="98" rx="24" fill="#0A0F1E" stroke="#2C3A5E" stroke-width="2"/><path d="M28 80 50 22 72 80" fill="none" stroke="url(#lgA)" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/><path d="M41 49l7 5-7 5M52 62h8" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
async function call(url,method,body){
  const r=await fetch(url,{method,credentials:"same-origin",headers:{"Content-Type":"application/json","X-Arve":"1"},body:body?JSON.stringify(body):undefined});
  if(r.status===401){showLogin();throw new Error("login")}
  const j=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(j.error||("HTTP "+r.status));
  return j}
const api=(path,method="GET",body)=>call("/api/v1"+path,method,body);          // API v1 (dipakai juga oleh aplikasi)
const papi=(path,body)=>call("/api"+path,body===undefined?"GET":"POST",body);   // API panel untuk menu pemilik
function toast(t,err){const d=document.createElement("div");if(err)d.className="err";d.textContent=t;$("#toast").appendChild(d);setTimeout(()=>d.remove(),err?7000:4000)}
const fail=x=>{if(x.message!=="login")toast(x.message,1)};
const I={overview:'<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
chat:'<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',documents:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
tasks:'<path d="M9 6h11M9 12h11M9 18h11"/><path d="m3 6 1.5 1.5L7 5M3 12l1.5 1.5L7 11M3 18l1.5 1.5L7 17"/>',
approvals:'<path d="M12 3 4 6v6c0 4.5 3.4 8.3 8 9 4.6-.7 8-4.5 8-9V6z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',perms:'<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',automations:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
agents:'<path d="M3 21h18M5 21V7l7-4 7 4v14"/><path d="M9 21v-5h6v5M9 10h.01M15 10h.01"/>',model:'<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
skills:'<path d="M12 2 3 7l9 5 9-5z"/><path d="m3 12 9 5 9-5M3 17l9 5 9-5"/>',rules:'<path d="M5 4h11l3 3v13H5z"/><path d="M9 10h6M9 14h6M9 18h3"/>',
integrations:'<path d="M9 7V3M15 7V3M7 7h10v4a5 5 0 0 1-10 0zM12 16v5"/>',reports:'<path d="M4 4h16v12H4z"/><path d="m4 16 4 4h8l4-4M12 7v6M9 10l3 3 3-3"/>',usage:'<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
logs:'<path d="M4 5h16M4 10h16M4 15h10M4 20h7"/>',audit:'<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
settings:'<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
clip:'<path d="m21 11-8.5 8.5a5 5 0 0 1-7-7L14 4a3.5 3.5 0 0 1 5 5l-8.5 8.5a2 2 0 0 1-3-3L15 7"/>'};
const ico=k=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${I[k]||""}</svg>`;
// Tiga menu: Chat, Tugas, Setelan. [kunci, judul, keterangan]; kunci halaman lama tetap agar tautan lama jalan
const PAGES=[["chat","Chat","Minta apa saja; kirim gambar dan dokumen"],
 ["tugas","Sekarang","Yang menunggu kamu, sedang dikerjakan, dan terjadwal"],["tasks","Semua tugas","Tambah, ubah status, batalkan, hapus"],
 ["approvals","Persetujuan","Aksi berisiko dan riwayat keputusanmu"],["automations","Jadwal","Tugas terjadwal: buat, jalankan, matikan, hapus"],
 ["setelan","Setelan",""],["integrations","Koneksi","Server MCP dan laporan bisnis"],["model","Model","Provider dan model yang dipakai agent"],["router","Router","Penyedia, combo, dan tes model"],
 ["usage","Pemakaian","Token per hari dan per model"],["perms","Aturan izin","Jangan pernah, tanya dulu, atau tidak usah tanya; batas keras"],
 ["skills","Skill","Lihat, ubah, buat, dan hapus skill"],["rules","Aturan & Memori","AGENTS.md global, memori agent, dan mcp.json"],
 ["documents","Dokumen","File yang disimpan dan lampiran chat"],["reports","Laporan masuk","Projek yang mengirim ringkasan ke agent, dan cara memasangnya"],
 ["overview","Ringkasan","Kesehatan sistem, tugas, dan aktivitas terbaru"],["settings","Sistem","Setelan agent, .env, izin, perangkat login, restart"],
 ["logs","Log","Aktivitas, log perusahaan, dan log tiap jadwal"],["audit","Audit","Catatan semua aksi yang mengubah sesuatu"],
 ["agents","Perusahaan","Divisi, profil, siklus, dan jadwal mode perusahaan"]];
const SECTIONS=[["chat","Chat"],["tugas","Tugas"],["setelan","Setelan"]];
const TASKTABS=["tugas","tasks","approvals","automations"];
// kelompok Setelan: [judul, ikon, keterangan, halaman]
const SETUP=[["Koneksi","integrations","GitHub dan server MCP",["integrations"]],["Model dan pemakaian","model","Model aktif, combo, dan pemakaian token",["model","router","usage"]],
 ["Izin","perms","Aturan izin, mode bebas, batas keras",["perms"]],["Skill dan memori","skills","Pasang skill, aturan, ingatan",["skills","rules"]],
 ["File","documents","Dokumen, lampiran, laporan masuk",["documents","reports"]],["Keamanan dan sistem","settings","Ringkasan, perangkat, audit, log, restart",["overview","settings","logs","audit"]],
 ["Lanjutan","agents","Mode perusahaan dan divisi",["agents"]]];
const sectionOf=p=>p==="chat"?"chat":TASKTABS.includes(p)?"tugas":"setelan";
const titleOf=k=>PAGES.find(x=>x[0]===k)[1];
let page="chat",timer=null,ESS=new Map(),ST={};
// Mode bebas: semua tindakan "ubah" jalan tanpa tanya; batas keras tetap ditanya
const freeText=f=>f.on?("⚡ Mode bebas aktif · "+(f.until?"sampai "+fmt(f.until):"sampai dimatikan")+" · batas keras tetap ditanya"):"";
async function freeBar(el){if(!el)return;try{const f=await api("/rules/free-mode");
  el.innerHTML=f.on?`<div class="free on"><span>${esc(freeText(f))}</span><button class="btn sm" id="fmo">Matikan</button></div>`
   :`<div class="free"><span class="k">Mode bebas: agent menjalankan semua tindakan tanpa minta izin (batas keras tetap ditanya).</span><select id="fmm"><option value="10">10 menit</option><option value="60">1 jam</option><option value="">Sampai dimatikan</option></select><button class="btn sm" id="fmn">Nyalakan</button></div>`;
  const off=el.querySelector("#fmo"),on=el.querySelector("#fmn");
  if(off)off.onclick=async()=>{try{await api("/rules/free-mode","DELETE");freeBar(el)}catch(x){fail(x)}};
  if(on)on.onclick=async()=>{const v=el.querySelector("#fmm").value;try{await api("/rules/free-mode","POST",{minutes:v?+v:null});toast("Mode bebas menyala");freeBar(el)}catch(x){fail(x)}}}catch(x){}}
// kartu izin di chat: Izinkan / Tolak, plus "Selalu izinkan" bila bukan batas keras
function askCard(a,d,done){a.className="ask";
  a.innerHTML=`<b>Butuh izin</b>${d.hard_limit?` <span class="k">🔒 batas keras: ${esc(d.hard_limit)}</span>`:d.reason&&d.reason.startsWith("aturan")?` <span class="k">${esc(d.reason)}</span>`:""}<div style="white-space:pre-wrap;margin:6px 0 10px">${esc(d.what)}</div><div class="tools"><button class="btn pri sm" data-ok="y">Izinkan</button>${d.file_grant?'<button class="btn sm" data-ok="a">Izinkan + file 10 menit</button>':""}${d.rule_pattern?`<button class="btn sm" data-ok="r" title="Simpan aturan: tidak usah tanya untuk ${esc(d.rule_pattern)}">Selalu izinkan ${esc(d.rule_pattern)}</button>`:""}<button class="btn sm" data-ok="n">Tolak</button></div>`;
  a.querySelectorAll("button").forEach(b=>b.onclick=async()=>{try{await api(`/chat/${d.task_id}/confirm`,"POST",{id:d.id,ok:b.dataset.ok});a.innerHTML=b.dataset.ok==="n"?"❌ ditolak":b.dataset.ok==="r"?"✅ diizinkan, aturan disimpan":"✅ diizinkan";done&&done()}catch(x){fail(x)}})}
function nav(){if(!$("#navit")){$("#nav").innerHTML=`<div class="brand">${LOGO(32)}<div><b>ARVE Agent</b><small>Dashboard pemilik</small></div><button type="button" class="btn" id="navx" aria-label="Tutup menu">✕</button></div><div id="navit"></div><div class="use" id="navuse"></div>
  <div class="hh"><span>Riwayat</span><button class="btn sm" id="newc">+ Baru</button></div><input id="hq" placeholder="Cari percakapan…"><div id="hist"></div><div class="foot" id="navver"></div>`;
    $("#newc").onclick=()=>openConv(0);$("#hq").oninput=hist;$("#navx").onclick=()=>drawer(false)}
  const cur=sectionOf(page);
  $("#navit").innerHTML=SECTIONS.map(([k,t])=>`<button class="it ${k===cur?"on":""}" data-p="${k}">${ico(k==="tugas"?"tasks":k==="setelan"?"settings":k)}<span>${t}</span>${k==="tugas"&&ST.waiting?`<span class="badge">${ST.waiting}</span>`:""}</button>`).join("");
  $("#navit").querySelectorAll("button[data-p]").forEach(b=>b.onclick=()=>go(b.dataset.p));
  $("#navuse").textContent=ST.today==null?"":`Hari ini ${num(ST.today)}${ST.limit?" dari "+num(ST.limit):""} token`;
  $("#navver").textContent=ST.version?"Versi "+ST.version:"";hist()}
function hist(){const el=$("#hist");if(!el)return;const q=$("#hq").value.trim().toLowerCase();
  const list=(ST.convs||[]).filter(c=>!q||String(c.title||"").toLowerCase().includes(q)).slice(0,ST.all||q?200:8);
  el.innerHTML=list.map(c=>`<button class="h ${page==="chat"&&c.id===ST.cid?"on":""}" data-c="${c.id}" title="${esc(c.title)} · ${fmt(c.updated_ts)}">${esc(c.title||"Percakapan")}</button>`).join("")+
    (!q&&(ST.convs||[]).length>8?`<button class="h" id="hall">${ST.all?"Ringkas":"Semua ("+ST.convs.length+")"}</button>`:"");
  el.querySelectorAll("[data-c]").forEach(b=>b.onclick=()=>openConv(+b.dataset.c));
  if($("#hall"))$("#hall").onclick=()=>{ST.all=!ST.all;hist()}}
async function loadHist(){try{ST.convs=(await api("/conversations")).items;hist()}catch(e){}}
function openConv(id){ST.cid=id;go("chat")}
// menu geser di HP: ditutup lewat ✕ atau ketuk di luar, halaman tidak berubah
function drawer(on){$("#nav").classList.toggle("open",on);$("#navbg").classList.toggle("on",on)}
$("#navbg").onclick=()=>drawer(false);
function subnav(){const el=$("#subnav"),sec=sectionOf(page),g=SETUP.find(x=>x[3].includes(page));
  el.hidden=sec==="chat"||page==="setelan";if(el.hidden){el.innerHTML="";return}
  const list=sec==="tugas"?TASKTABS:g[3];
  el.innerHTML=(g?'<button class="btn sm" data-p="setelan">‹ Setelan</button>':"")+`<div class="tabs">${list.map(k=>`<button data-p="${k}" class="${k===page?"on":""}">${esc(titleOf(k))}</button>`).join("")}</div>`+
    (g&&g[3].includes("settings")?'<button class="btn sm" id="out">Keluar</button>':"");
  el.querySelectorAll("[data-p]").forEach(b=>b.onclick=()=>go(b.dataset.p));
  if($("#out"))$("#out").onclick=async()=>{await fetch("/api/logout",{method:"POST",headers:{"X-Arve":"1"}});showLogin()}}
function go(p){if(!PAGES.some(x=>x[0]===p))p="chat";page=p;history.replaceState(null,"","#"+p);clearInterval(timer);ESS.forEach(x=>x.close());ESS.clear();nav();subnav();unsheet();drawer(false);
  const pg=PAGES.find(x=>x[0]===p),sec=sectionOf(p),g=SETUP.find(x=>x[3].includes(p));
  const title=sec==="tugas"?"Tugas":g?g[0]:pg[1];$("#title").textContent=title;$("#sub").textContent=pg[2];document.title=title+" · ARVE Agent";
  $("#content").innerHTML='<div class="empty">Memuat…</div>';
  R[p]().catch(e=>{if(e.message!=="login")$("#content").innerHTML=`<div class="empty s-failed">${esc(e.message)}</div>`})}
// layar sempit: detail tampil sebagai lembar di bawah, tidak tersembunyi di ujung daftar
function sheet(d){if(!d||!matchMedia("(max-width:980px)").matches)return;d.classList.add("open");d.scrollTop=0;$("#shade").hidden=false}
function unsheet(){document.querySelectorAll(".detail.open").forEach(d=>d.classList.remove("open"));$("#shade").hidden=true}
$("#shade").onclick=unsheet;
// tabel dengan pencarian, filter, halaman, dan keadaan kosong
function table(el,rows,cols,{filters=[],onRow=null,per=15,search=true}={}){
  let q="",f={},pg=0,sel=null;
  function draw(){const list=rows.filter(r=>(!q||JSON.stringify(r).toLowerCase().includes(q))&&Object.entries(f).every(([k,v])=>!v||String(r[k])===v));
    const n=Math.max(1,Math.ceil(list.length/per));pg=Math.min(pg,n-1);const part=list.slice(pg*per,pg*per+per);
    el.querySelector(".tb").innerHTML=list.length?`<div class="tbwrap"><table><tr>${cols.map(c=>`<th>${c[1]}</th>`).join("")}</tr>${part.map(r=>`<tr data-i="${rows.indexOf(r)}" class="${onRow?"click":""} ${r===sel?"sel":""}">${cols.map(c=>`<td>${c[2]?c[2](r):esc(r[c[0]])}</td>`).join("")}</tr>`).join("")}</table></div>
      <div class="pager">${n>1?`<button class="btn sm" ${pg?"":"disabled"} data-pg="-1">‹</button>${pg+1} / ${n} · `:""}${list.length} baris${n>1?`<button class="btn sm" ${pg<n-1?"":"disabled"} data-pg="1">›</button>`:""}</div>`:'<div class="empty">Belum ada data.</div>';
    el.querySelectorAll("[data-pg]").forEach(b=>b.onclick=()=>{pg+=+b.dataset.pg;draw()});
    if(onRow)el.querySelectorAll("tr[data-i]").forEach(t=>t.onclick=e=>{if(e.target.closest("button,input,select,a"))return;sel=rows[+t.dataset.i];draw();onRow(sel);const sp=el.closest(".split");if(sp)sheet(sp.querySelector(".detail"))})}
  el.innerHTML=`<div class="tools">${search?'<input class="q" placeholder="Cari…">':""}${filters.map(([k,label,opts])=>`<select data-f="${k}"><option value="">${label}: semua</option>${opts.map(o=>`<option>${esc(o)}</option>`).join("")}</select>`).join("")}</div><div class="tb"></div>`;
  if(search)el.querySelector(".q").oninput=e=>{q=e.target.value.toLowerCase();pg=0;draw()};
  el.querySelectorAll("select[data-f]").forEach(s=>s.onchange=()=>{f[s.dataset.f]=s.value;pg=0;draw()});
  draw()}
function tabs(el,list,onPick){let cur=list[0][0];
  const draw=()=>{el.querySelector(".tabs").innerHTML=list.map(([k,t])=>`<button data-t="${k}" class="${k===cur?"on":""}">${esc(t)}</button>`).join("");
    el.querySelectorAll(".tabs button").forEach(b=>b.onclick=()=>{cur=b.dataset.t;draw()});onPick(cur,el.querySelector(".tbody"))};
  el.innerHTML='<div class="tabs"></div><div class="tbody"></div>';draw()}
const st=s=>`<span class="pill s-${esc(s)}">${esc(s)}</span>`;
const STATUSES=["pending","planning","running","review","completed","approval_required","failed","cancelled"];
const FINAL=["completed","failed","cancelled"];
const bars=items=>{const mx=Math.max(1,...items.map(d=>(d.in||0)+(d.out||0)));
  return items.length?`<div class="bar">${items.map(d=>`<div title="${esc(d.day)}: ${num((d.in||0)+(d.out||0))} token" style="height:${100*((d.in||0)+(d.out||0))/mx}%"></div>`).join("")}</div>`:'<div class="empty">Belum ada pemakaian.</div>'};
function editor(el,{title,hint="",text,save,extra=""}){
  el.innerHTML=`<div class="card"><div class="row"><div><h3>${esc(title)}</h3>${hint?`<p class="hint">${hint}</p>`:""}</div><div class="tools">${extra}<button class="btn pri" data-save>Simpan</button></div></div>
  <textarea class="code" spellcheck="false">${esc(text)}</textarea></div>`;
  el.querySelector("[data-save]").onclick=async()=>{try{const r=await save(el.querySelector("textarea").value);toast((r&&r.info)||"Tersimpan")}catch(x){fail(x)}}}
// lampiran: unduh lewat /api/v1/files/{id}/content (cookie panel); tampil sebagai chip
const att=f=>`<a class="att" href="${esc(f.url||("/api/v1/files/"+f.id+"/content"))}" download title="Unduh ${esc(f.name)}">📎 <span>${esc(f.name)}</span><small>${size(f.size)}</small></a>`;
const b64=file=>new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(String(r.result).split(",")[1]||"");r.onerror=()=>no(new Error("file tidak bisa dibaca"));r.readAsDataURL(file)});
async function upload(file,cid){return api("/files","POST",{name:file.name||"tempel.png",mime:file.type||"",data:await b64(file),...(cid?{conversation_id:cid}:{})})}
const hm=ts=>new Date(ts*1000).toLocaleTimeString("id-ID",{hour:"2-digit",minute:"2-digit"});
const clip=(t,n)=>{t=String(t||"");return t.length>n?t.slice(0,n)+"…":t};
const apCard=x=>`<div class="tc"><b>Butuh izinmu</b><div class="t">${esc(clip(x.preview||x.why||x.tool,400))}</div><div class="tools"><button class="btn bad" data-ap="${x.id}" data-d="reject">Tolak</button><button class="btn pri" data-ap="${x.id}" data-d="approve">Izinkan</button></div></div>`;
const wireAp=(el,done)=>el.querySelectorAll("[data-ap]").forEach(b=>b.onclick=async()=>{b.disabled=true;try{const x=await api(`/approvals/${b.dataset.ap}/decision`,"POST",{decision:b.dataset.d});toast(x.result||"OK")}catch(x){fail(x)}done()});
// panel Tugas (dipakai di samping Chat dan di halaman Tugas): semua dari data server, tanpa panggilan AI
async function drawPane(el,full){if(!el)return;
  const [a,t,w]=await Promise.all([api("/approvals?status=pending"),api("/tasks?owner=background&limit=60"),api("/workflows")]);
  const open=t.items.filter(x=>!FINAL.includes(x.status)).slice(0,12);
  const cards=(await Promise.all(open.map(x=>api(`/background/${x.id}?after=999999999999`).catch(()=>null)))).filter(Boolean);
  const ask=cards.filter(c=>c.state==="waiting"),work=cards.filter(c=>c.state==="running"||c.state==="queued"),running=w.items.filter(j=>j.running_since),jobs=w.items.filter(j=>j.enabled&&!j.running_since),done=full?t.items.filter(x=>FINAL.includes(x.status)).slice(0,8):[];
  ST.waiting=a.items.length+ask.length;nav();
  const key=JSON.stringify([a.items.map(x=>x.id),cards.map(c=>[c.id,c.state,c.steps_done,c.steps_total,c.current,c.question]),running,jobs,done.map(x=>x.id)]);
  if(el.dataset.key===key||(el.contains(document.activeElement)&&document.activeElement.tagName==="INPUT"))return;el.dataset.key=key;
  const h=(t,n)=>n?`<h4>${t} · ${n}</h4>`:"";
  el.innerHTML=h("Menunggu kamu",a.items.length+ask.length)+
    a.items.map(apCard).join("")+
    ask.map(c=>`<div class="tc"><b class="t">${esc((c.question||{}).text||"Menunggu jawabanmu")}</b><span class="k">Dari tugas: ${esc(c.title)}</span>${((c.question||{}).options||[]).length?`<div class="tools">${c.question.options.map(o=>`<button class="btn" data-ans="${c.id}" data-v="${esc(o)}">${esc(o)}</button>`).join("")}</div>`:""}<form class="tools" data-f="${c.id}"><input placeholder="Jawab…" aria-label="Jawaban"><button class="btn">Kirim</button></form></div>`).join("")+
    h("Sedang dikerjakan",work.length+running.length)+
    running.map(j=>`<button type="button" class="tc go" data-job><b>${esc(clip(j.prompt||j.kind,80))}</b><span class="k s-running">⏳ Jadwal ${esc(j.schedule)} · sejak ${hm(j.running_since)}</span></button>`).join("")+
    work.map(c=>`<button type="button" class="tc go" data-conv="${c.conversation_id||0}"><b>${esc(c.title)}</b>${c.steps_total?`<div class="prog"><div style="width:${100*c.steps_done/c.steps_total}%"></div></div>`:""}<span class="k">${c.state==="queued"?"Antre":"Dikerjakan"}${c.steps_total?` · ${c.steps_done} dari ${c.steps_total} langkah`:""}${c.current?" · "+esc(clip(c.current,60)):""}</span></button>`).join("")+
    h("Terjadwal",jobs.length)+
    jobs.map(j=>`<button type="button" class="tc go" data-job><b>${esc(clip(j.prompt||j.kind,80))}</b><span class="k">${esc(j.schedule)}</span></button>`).join("")+
    (done.length?`<h4>Selesai terakhir</h4>`+done.map(x=>`<button type="button" class="tc go" data-done><b>${esc(x.title)}</b><span class="k">${st(x.status)} ${fmt(x.updated_ts)}</span></button>`).join(""):"")
    ||`<div class="empty">Tidak ada yang menunggu atau berjalan.</div>`;
  const redo=()=>{el.dataset.key="";drawPane(el,full).catch(fail)};
  const answer=async(id,text)=>{try{toast((await api(`/background/${id}/message`,"POST",{text})).info||"Terkirim")}catch(x){fail(x)}document.activeElement.blur();redo()};
  wireAp(el,redo);
  el.querySelectorAll("[data-ans]").forEach(b=>b.onclick=()=>{b.disabled=true;answer(b.dataset.ans,b.dataset.v)});
  el.querySelectorAll("form[data-f]").forEach(f=>f.onsubmit=e=>{e.preventDefault();const v=f.querySelector("input").value.trim();if(v)answer(f.dataset.f,v)});
  el.querySelectorAll("[data-conv]").forEach(b=>b.onclick=()=>+b.dataset.conv?openConv(+b.dataset.conv):go("tasks"));
  el.querySelectorAll("[data-job]").forEach(b=>b.onclick=()=>go("automations"));el.querySelectorAll("[data-done]").forEach(b=>b.onclick=()=>go("tasks"))}
// pemberitahuan versi baru (Setelan dan Ringkasan)
const updBanner=p=>p.latest?`<div class="banner"><p><b>Versi baru ${esc(p.latest)} tersedia.</b> <span class="k">Terpasang ${esc(p.version)}. Update mengambil versi terbaru lalu me-restart agent (±1 menit); konfigurasi tetap.</span></p><button class="btn pri" id="upd">Update sekarang</button></div>`:"";
function wireUpd(){if($("#upd"))$("#upd").onclick=async e=>{const b=e.target;b.disabled=true;b.textContent="Memperbarui…";
  try{const r=await papi("/update",{});toast(r.message);setTimeout(()=>location.reload(),70000)}catch(x){b.disabled=false;b.textContent="Update sekarang";fail(x)}}}
const R={
async tugas(){$("#content").innerHTML='<div class="pane setup" id="pane"><div class="empty">Memuat…</div></div>';const el=$("#pane");await drawPane(el,true);
  clearInterval(timer);timer=setInterval(()=>page==="tugas"&&drawPane($("#pane"),true).catch(()=>{}),8000)},
async setelan(){const p=await papi("/status");if(page!=="setelan")return;
  $("#content").innerHTML=`<div class="setup">${updBanner(p)}${SETUP.map(([t,k,d,ps])=>`<button class="sli" data-p="${ps[0]}">${ico(k)}<div><b>${t}</b><span class="k">${d}</span></div><span class="k">›</span></button>`).join("")}
    <button class="btn" id="stopbtn" style="justify-content:center;min-height:48px;margin-top:10px"></button><span class="k">Versi server dan tombol keluar ada di Keamanan dan sistem.</span></div>`;
  $("#content").querySelectorAll(".sli").forEach(b=>b.onclick=()=>go(b.dataset.p));wireUpd();stopText();$("#stopbtn").onclick=toggleStop},
async overview(){const [s,h,y,p]=await Promise.all([api("/dashboard/summary"),api("/usage/history?days=14"),api("/system"),papi("/status")]);
  const by=s.tasks.by_status||{};
  $("#content").innerHTML=updBanner(p)+
  `<div class="grid">
  <div class="card stat"><div class="k">Sistem</div><div class="v ${s.emergency?"s-failed":"s-ok"}">${s.emergency?"Berhenti":"Sehat"}</div><div class="f">v${esc(s.version)} · aktif ${Math.floor((s.uptime||0)/3600)} jam</div></div>
  <div class="card stat"><div class="k">Tugas aktif</div><div class="v">${num(s.tasks.open)}</div><div class="f">${num(by.completed)} selesai</div></div>
  <div class="card stat"><div class="k">Persetujuan menunggu</div><div class="v ${s.approvals_pending?"s-pending":""}">${num(s.approvals_pending)}</div><div class="f">${p.grant?"izin file 10 menit aktif":"izin file normal"}</div></div>
  <div class="card stat"><div class="k">Token hari ini</div><div class="v">${num(s.usage.today_total)}</div><div class="f">bulan ini ${num(s.usage.month_total)}${s.over_budget?` · <span class="s-failed">batas ${esc(s.over_budget)} lewat</span>`:""}</div></div>
  <div class="card stat"><div class="k">Server</div><div class="v">${y.rss_mb??"-"} MB</div><div class="f">disk ${y.disk_used_pct}% · DB ${y.db_mb} MB${y.load?" · beban "+y.load[0]:""}</div></div>
  <div class="card stat"><div class="k">Jadwal aktif</div><div class="v">${num(s.workflows_active)}</div><div class="f">${s.busy?"agent sedang bekerja":"agent siaga"}</div></div></div>
  <div class="card"><h3>Pemakaian token 14 hari</h3>${bars(h.items)}</div>
  <div class="card"><h3>Aktivitas terbaru</h3><div class="feed">${(s.notices||[]).slice().reverse().map(n=>`<div><span class="k">${esc(n.t)}</span> &nbsp;${esc(n.text.split("\n")[0])}</div>`).join("")||'<div class="empty">Belum ada aktivitas.</div>'}</div></div>`;
  wireUpd();
  timer=setInterval(()=>page==="overview"&&R.overview().catch(()=>{}),15000)},
async chat(){let cid=null,pend=[],lastId=0,bgKey="",tick=0;
  $("#content").innerHTML=`<div class="home"><div class="chat"><div id="freebar"></div><div id="topics"></div><div class="msgs" id="msgs"><div class="empty">Minta apa saja…</div></div>
  <div class="bgbar" id="bgbar"></div><form id="cf" class="composer"><div class="pend" id="pend"></div><div class="rowc"><button type="button" class="btn" id="attb" title="Lampirkan gambar atau dokumen">${ico("clip")}</button>
  <input type="file" id="fi" multiple hidden><select id="mode" title="Lawan bicara"><option value="agent">Agent</option><option value="ceo">CEO</option></select>
  <textarea id="txt" rows="2" placeholder="Tulis pesan… (Ctrl+Enter kirim; tarik atau tempel file untuk melampirkan)"></textarea><button class="btn pri" id="send">Kirim</button></div></form></div>
  <aside class="side"><h3 style="margin:0 0 4px">Tugas</h3><div class="pane" id="pane"></div></aside></div>`;
  const box=$("#msgs");freeBar($("#freebar"));
  const add=(role,text,files)=>{if(box.querySelector(".empty"))box.innerHTML="";const d=document.createElement("div");d.className="m "+role;d.textContent=text;
    if(files&&files.length){const w=document.createElement("div");w.className="files";w.innerHTML=files.map(att).join("");d.appendChild(w)}box.appendChild(d);box.scrollTop=1e9;return d};
  const drawPend=()=>{$("#pend").innerHTML=pend.map((f,i)=>`<span class="att">${f.prev?`<img src="${f.prev}" alt="">`:"📄"}<span>${esc(f.file.name||"tempel.png")}</span><small>${size(f.file.size)}</small><button type="button" data-x="${i}" title="Buang">×</button></span>`).join("");
    $("#pend").querySelectorAll("[data-x]").forEach(b=>b.onclick=()=>{pend.splice(+b.dataset.x,1);drawPend()})};
  const pick=files=>{for(const f of files){if(pend.length>=10){toast("Maksimal 10 lampiran per pesan",1);break}const it={file:f,prev:""};pend.push(it);
    if(/^image\//.test(f.type)&&f.size<8e6){const r=new FileReader();r.onload=()=>{it.prev=r.result;drawPend()};r.readAsDataURL(f)}}drawPend()};
  $("#attb").onclick=()=>$("#fi").click();$("#fi").onchange=e=>{pick(e.target.files);e.target.value=""};
  const cf=$("#cf");cf.ondragover=e=>{e.preventDefault();cf.classList.add("drag")};cf.ondragleave=()=>cf.classList.remove("drag");
  cf.ondrop=e=>{e.preventDefault();cf.classList.remove("drag");pick(e.dataTransfer.files)};
  $("#txt").onpaste=e=>{const fs=[...(e.clipboardData||{}).files||[]];if(fs.length){e.preventDefault();pick(fs)}};
  // topik: percakapan bernama dengan riwayat dan catatan pendek sendiri
  let topics=[];
  const fresh=()=>{cid=null;ST.cid=0;hist();lastId=0;drawBg([]);ESS.forEach(x=>x.close());ESS.clear();box.innerHTML='<div class="empty">Percakapan baru.</div>';drawTopics()};
  async function drawTopics(){try{topics=(await api("/topics")).items}catch(e){return}const el=$("#topics");if(!el)return;const t=topics.find(x=>x.conversation_id===cid);
    el.innerHTML=`<div class="topics"><button type="button" class="btn sm ${t?"":"on"}" data-c="">Umum</button>${topics.map(x=>`<button type="button" class="btn sm ${x.conversation_id===cid?"on":""}" data-c="${x.conversation_id}">${esc(x.name)}</button>`).join("")}<button type="button" class="btn sm" data-new>+ Topik</button></div>`+
      (t?`<div class="tnote"><span>Catatan topik: ${t.note?esc(t.note):"belum ada"}</span> <button type="button" class="btn sm" data-note>Ubah</button> <button type="button" class="btn sm" data-drop>Lepas topik</button></div>`:"");
    el.querySelectorAll("[data-c]").forEach(b=>b.onclick=async()=>{try{if(b.dataset.c)return await open(+b.dataset.c);
      const g=(await api("/conversations")).items.find(x=>x.mode==="agent"&&x.title!=="⏰ Hasil jadwal"&&!topics.some(y=>y.conversation_id===x.id));g?await open(g.id):fresh()}catch(e){fail(e)}});
    el.querySelector("[data-new]").onclick=async()=>{const n=prompt("Nama topik baru (mis. Toko):");if(!n||!n.trim())return;try{const r=await api("/topics","POST",{name:n});await open(r.conversation_id)}catch(e){fail(e)}};
    if(t){el.querySelector("[data-note]").onclick=async()=>{const n=prompt("Catatan pendek untuk topik ini (maks 600 huruf):",t.note);if(n===null)return;try{await api("/topics/"+cid,"PATCH",{note:n});drawTopics()}catch(e){fail(e)}};
      el.querySelector("[data-drop]").onclick=async()=>{if(!confirm(`Lepas topik "${t.name}"? Percakapannya tetap ada di daftar.`))return;try{await api("/topics/"+cid,"DELETE");drawTopics()}catch(e){fail(e)}}}}
  async function open(id){cid=id;ST.cid=id;hist();drawTopics();box.innerHTML="";bgKey="";const m=await api(`/conversations/${id}/messages`);m.items.forEach(x=>add(x.role,x.content,(x.meta||{}).files));lastId=m.items.length?m.items[m.items.length-1].id:0;if(!m.items.length)box.innerHTML='<div class="empty">Kosong.</div>';
    ESS.forEach(x=>x.close());ESS.clear();try{const c1=await api(`/conversations/${id}`);(c1.active_task_ids||[]).forEach(t=>follow(t,`/api/v1/chat/stream/${t}`,true))}catch(e){}bgPoll()}
  // tugas latar belakang: chat tetap bisa dipakai; hasilnya masuk sebagai pesan baru
  const drawBg=items=>{const el=$("#bgbar");if(!el)return;el.innerHTML=items.map(b=>`<div class="bgi">${b.running?"⏳":"🕒"}<span title="${esc(b.title)}">#${b.id} ${esc(b.title)} · ${b.running?`${b.kind==="chat"?"dikerjakan":"berjalan"}, langkah ${b.steps}${b.last_tool?" ("+esc(b.last_tool)+")":""}`:b.status==="approval_required"?"menunggu izin":b.status==="review"?"menunggu jawabanmu (balas di chat)":"antre ke-"+(b.queue_position||"?")}</span><button class="btn sm" data-n="${b.id}">Arahkan</button><button class="btn sm" data-x="${b.id}">Hentikan</button></div>`+(b.ask?`<div class="bga" data-a="${b.id}"></div>`:"")).join("");
    items.forEach(b=>{if(b.ask){const a=el.querySelector(`[data-a="${b.id}"]`);askCard(a,b.ask,()=>{bgKey="";setTimeout(bgPoll,800)})}});
    el.querySelectorAll("[data-n]").forEach(x=>x.onclick=async()=>{const t=prompt("Arahan untuk tugas #"+x.dataset.n+":");if(!t||!t.trim())return;try{const r=await api(`/background/${x.dataset.n}/note`,"POST",{text:t});toast(r.info)}catch(e){fail(e)}});
    el.querySelectorAll("[data-x]").forEach(x=>x.onclick=async()=>{if(!confirm("Hentikan tugas #"+x.dataset.x+"?"))return;try{await api(`/background/${x.dataset.x}/cancel`,"POST",{});toast("Dihentikan");bgPoll()}catch(e){fail(e)}})};
  async function bgPoll(){if(page!=="chat"||!cid)return drawBg([]);try{const c2=await api(`/conversations/${cid}`);const items=c2.background||[];
      const key=items.map(b=>b.id+b.status+b.steps+(b.ask?b.ask.id:"")).join();if(key!==bgKey){bgKey=key;drawBg(items)}
      const m=await api(`/conversations/${cid}/messages?after=${lastId}`);m.items.forEach(x=>{lastId=Math.max(lastId,x.id);if((x.meta||{}).background&&x.role==="assistant")add("assistant",x.content,(x.meta||{}).files)})}catch(e){}}
  const side=()=>drawPane($("#pane"),false).catch(()=>{});
  timer=setInterval(()=>{if(page!=="chat")return;bgPoll();if(++tick%3===0)side()},4000);side();
  // buka percakapan terakhir; pertama kali: obrolan umum terbaru; 0 = percakapan baru
  if(ST.cid==null){try{const [cv,tp]=await Promise.all([api("/conversations"),api("/topics")]);ST.convs=cv.items;const g=cv.items.find(x=>x.mode==="agent"&&x.title!=="⏰ Hasil jadwal"&&!tp.items.some(y=>y.conversation_id===x.id));ST.cid=g?g.id:0}catch(e){}}
  if(page!=="chat")return;
  if(ST.cid)open(ST.cid).catch(()=>{ST.cid=0;fresh()});else drawTopics();hist();
  $("#txt").onkeydown=e=>{if(e.key==="Enter"&&(e.ctrlKey||e.metaKey))cf.requestSubmit()};
  cf.onsubmit=async e=>{e.preventDefault();const t=$("#txt").value.trim();if(!t&&!pend.length)return;$("#send").disabled=true;
    try{const ups=[];for(let i=0;i<pend.length;i++){$("#send").textContent=`Mengunggah ${i+1}/${pend.length}…`;ups.push(await upload(pend[i].file,cid))}
      $("#send").textContent="Kirim";
      const r=await api("/chat","POST",{text:t,conversation_id:cid,mode:$("#mode").value,...(ups.length?{files:ups.map(f=>f.id)}:{})});
      if(cid!==r.conversation_id){cid=r.conversation_id;ST.cid=cid;loadHist();const m0=await api(`/conversations/${cid}/messages`);lastId=m0.items.length?m0.items[m0.items.length-1].id:0}$("#txt").value="";pend=[];drawPend();add("user",t,ups);
      follow(r.task_id,r.stream,false);
    }catch(x){fail(x)}finally{$("#send").disabled=false;$("#send").textContent="Kirim"}};
  // setiap pesan dikerjakan di latar belakang: kolom chat tidak pernah dikunci, dan beberapa jawaban bisa berjalan bersamaan
  function follow(tid,url,replay){if(ESS.has(tid))return;let ans=null,quiet=replay;const es=new EventSource(url);ESS.set(tid,es);
    const end=()=>{es.close();ESS.delete(tid);bgPoll()};
    es.addEventListener("assistant.delta",ev=>{const d=JSON.parse(ev.data);(ans=ans||add("assistant","")).textContent=d.text;box.scrollTop=1e9});
    es.addEventListener("tool.result",ev=>{if(quiet)return;const d=JSON.parse(ev.data);add("ev","🔧 "+(d.role?d.role+" › ":"")+d.tool)});
    es.addEventListener("info",ev=>{const d=JSON.parse(ev.data);if(/^Antre/.test(d.text||""))add("ev","🕒 "+d.text)});
    es.addEventListener("file",ev=>{const d=JSON.parse(ev.data);add("assistant",d.caption||"",[d.file])});
    es.addEventListener("agent.started",ev=>add("ev","▶ "+JSON.parse(ev.data).agent+" mulai"));
    es.addEventListener("agent.completed",ev=>add("ev","✓ "+JSON.parse(ev.data).agent+" selesai"));
    es.addEventListener("approval.required",ev=>{const d=JSON.parse(ev.data);askCard(add("ev",""),{...d,task_id:d.task_id||tid})});
    es.addEventListener("task.completed",ev=>{const d=JSON.parse(ev.data);if(!d.background)(ans=ans||add("assistant","")).textContent=d.text;end()});
    es.addEventListener("task.failed",ev=>{const d=JSON.parse(ev.data);if(!d.background)add("assistant","⚠️ "+d.error);end()});
    es.onerror=()=>{if(es.readyState===2){ESS.delete(tid)}}}},
async documents(){
  tabs($("#content"),[["saved","Dokumen tersimpan"],["all","Semua lampiran"]],async(k,el)=>{el.innerHTML='<div class="empty">Memuat…</div>';
    try{const f=await api("/files?limit=500"+(k==="saved"?"&saved=1":""));
      el.innerHTML=`<div class="card"><div class="row"><p class="hint" style="margin:0">${k==="saved"?"Dokumen tersimpan permanen dan bisa dibaca agent kapan saja.":`Lampiran yang tidak disimpan ke Dokumen dihapus otomatis setelah ${f.keep_days} hari.`}</p>
      <div class="tools"><input type="file" id="du" multiple hidden><button class="btn pri" id="dub">${ico("clip")} Unggah ke Dokumen</button></div></div><div id="dt"></div></div>`;
      $("#dub").onclick=()=>$("#du").click();
      $("#du").onchange=async e=>{const fs=[...e.target.files];for(const x of fs){try{const u=await upload(x);await api("/files/"+u.id,"PATCH",{saved:true});toast(x.name+" tersimpan")}catch(err){fail(err)}}go("documents")};
      table($("#dt"),f.items,[["name","Nama",r=>att(r)],["kind","Jenis"],["origin","Dari",r=>r.origin==="agent"?"agent":"kamu"],["created_ts","Waktu",r=>fmt(r.created_ts)],
        ["expires_ts","Status",r=>r.saved?'<span class="s-ok">tersimpan</span>':`<span class="k">hapus ${fmt(r.expires_ts)}</span>`],
        ["x","",r=>`<div class="tools"><button class="btn sm" data-sv="${r.id}" data-v="${r.saved?0:1}">${r.saved?"Lepas":"Simpan"}</button><button class="btn bad sm" data-del="${r.id}">Hapus</button></div>`]],
        {filters:[["kind","Jenis",[...new Set(f.items.map(x=>x.kind))]]],per:20});
      $("#dt").onclick=async e=>{const d=e.target.dataset;try{if(d.sv){await api("/files/"+d.sv,"PATCH",{saved:d.v==="1"});go("documents")}
        if(d.del&&confirm("Hapus file ini?")){await api("/files/"+d.del,"DELETE");go("documents")}}catch(x){fail(x)}}}
    catch(x){el.innerHTML=`<div class="empty s-failed">${esc(x.message)}</div>`}})},
async tasks(){const t=await api("/tasks?limit=500");
  $("#content").innerHTML=`<form id="tf" class="card tools"><input id="tt1" placeholder="Judul tugas baru" style="flex:1;min-width:200px" required><input id="to" placeholder="Pemilik (mis. ceo)" size="14"><input id="td1" placeholder="Detail (opsional)" style="flex:1;min-width:200px"><button class="btn pri">Tambah tugas</button></form>
  <div class="split" style="margin-top:16px"><div class="card" id="tt"></div><div class="detail" id="td"><span class="ph">Pilih tugas untuk melihat detail.</span></div></div>`;
  $("#tf").onsubmit=async e=>{e.preventDefault();try{await api("/tasks","POST",{title:$("#tt1").value,owner:$("#to").value||"ceo",detail:$("#td1").value});toast("Tugas ditambahkan");go("tasks")}catch(x){fail(x)}};
  table($("#tt"),t.items,[["id","#"],["title","Judul"],["owner","Pemilik"],["status","Status",r=>st(r.status)],["updated_ts","Diubah",r=>fmt(r.updated_ts)]],
   {filters:[["status","Status",STATUSES],["owner","Pemilik",[...new Set(t.items.map(x=>x.owner))]]],onRow:async r=>{try{const d=await api("/tasks/"+r.id);
    $("#td").innerHTML=`<h3 style="margin:0">#${d.id} ${esc(d.title)}</h3>${st(d.status)} <span class="k">· ${esc(d.owner)}</span>\n\n${esc(d.detail)}\n\n<b>Hasil</b>\n${esc(d.result||"-")}\n\n<b>Token</b> ${num(d.usage.tokens_in)} masuk · ${num(d.usage.tokens_out)} keluar\n\n<b>Ubah status</b>\n<div class="tools"><select id="ts">${STATUSES.map(x=>`<option ${x===d.status?"selected":""}>${x}</option>`).join("")}</select><input id="tn" placeholder="Catatan (opsional)" style="flex:1"><button class="btn sm" id="tsv">Simpan</button></div>\n<div class="tools">`+
    (FINAL.includes(d.status)?`<button class="btn bad sm" id="tdel">Hapus tugas</button>`:`<button class="btn bad sm" id="cx">Batalkan</button>`)+`</div>\n<b>Riwayat</b>\n<span class="k">${d.events.map(e=>`${fmt(e.ts)} ${esc(e.kind)} ${esc(JSON.stringify(e.data))}`).join("\n")}</span>`;
    $("#tsv").onclick=async()=>{try{await api("/tasks/"+d.id,"PATCH",{status:$("#ts").value,note:$("#tn").value});toast("Tersimpan");go("tasks")}catch(x){fail(x)}};
    if($("#cx"))$("#cx").onclick=async()=>{try{await api(`/tasks/${d.id}/cancel`,"POST",{});go("tasks")}catch(x){fail(x)}};
    if($("#tdel"))$("#tdel").onclick=async()=>{if(!confirm(`Hapus tugas #${d.id}?`))return;try{await api("/tasks/"+d.id,"DELETE",{});go("tasks")}catch(x){fail(x)}}}catch(x){fail(x)}}})},
async approvals(){const a=await api("/approvals?limit=500");
  const wait=a.items.filter(x=>x.status==="pending");
  $("#content").innerHTML=(wait.length?`<div class="pane setup" id="apnow" style="margin-bottom:16px"><h4>Menunggu kamu · ${wait.length}</h4>${wait.map(apCard).join("")}</div>`:"")+'<div class="split"><div class="card" id="pt"></div><div class="detail" id="pd"><span class="ph">Pilih permintaan.</span></div></div>';
  if(wait.length)wireAp($("#apnow"),()=>{head();go("approvals")});
  table($("#pt"),a.items,[["id","#"],["role","Divisi"],["tool","Aksi"],["status","Status",r=>st(r.status)],["created","Dibuat"]],{filters:[["status","Status",["pending","approved","rejected","expired","running"]]],
   onRow:r=>{$("#pd").innerHTML=`<h3 style="margin:0">#${r.id} ${esc(r.tool)}</h3>${st(r.status)}\n\n${esc(r.why)}\n\n<pre>${esc(r.preview||r.args)}</pre>\n${esc(r.result||"")}\n`+(r.status==="pending"?`<div class="tools"><button class="btn pri" data-d="approve">Setujui</button><button class="btn" data-d="reject">Tolak</button></div>`:"");
    $("#pd").querySelectorAll("[data-d]").forEach(b=>b.onclick=async()=>{try{const x=await api(`/approvals/${r.id}/decision`,"POST",{decision:b.dataset.d});toast(x.result||"OK")}catch(x){fail(x)}go("approvals")})}})},
async perms(){const r=await api("/rules");const L=r.labels;
  $("#content").innerHTML=`<form id="rf" class="card"><h3>Aturan baru</h3><p class="hint">Pola tindakan: tool koneksi <code>github:create_branch</code> atau <code>github:*</code>, perintah shell <code>shell:npm test</code> (cocok juga dengan argumen di belakangnya), atau tool bawaan <code>write_file</code>. Bila beberapa aturan cocok, yang paling ketat menang. Aturan "tidak usah tanya" berlaku di chat dan tugas latar belakang, tidak untuk jadwal dan mode perusahaan.</p>
  <div class="tools"><select id="ra">${Object.entries(L).map(([k,v])=>`<option value="${k}">${esc(v)}</option>`).join("")}</select><input id="rp" placeholder="github:create_branch" style="flex:1;min-width:200px" required><input id="rn" placeholder="Catatan (opsional)" style="flex:1;min-width:160px"><button class="btn pri">Simpan</button></div></form>
  <div class="card" style="margin-top:16px"><h3>Mode bebas</h3><div id="freebar"></div></div>
  <div class="card" style="margin-top:16px" id="rt"></div>
  <div class="card" style="margin-top:16px"><h3>🔒 Batas keras</h3><p class="hint">Selalu minta izin, apa pun aturan atau mode izinnya, dan tidak bisa dimatikan. Aturan "jangan pernah" tetap bisa memblokirnya.</p>${r.hard_limits.map(h=>`<div><b>${esc(h.category)}</b> <span class="k">${esc(h.examples)}</span></div>`).join("")}</div>`;
  freeBar($("#freebar"));
  $("#rf").onsubmit=async e=>{e.preventDefault();try{const x=await api("/rules","POST",{action:$("#ra").value,pattern:$("#rp").value,note:$("#rn").value});toast(x.warning||"Aturan disimpan",!!x.warning);go("perms")}catch(x){fail(x)}};
  table($("#rt"),r.items,[["pattern","Pola"],["action","Aturan",x=>`<select data-u="${x.id}">${Object.entries(L).map(([k,v])=>`<option value="${k}" ${k===x.action?"selected":""}>${esc(v)}</option>`).join("")}</select>`],["note","Catatan"],["source","Dari"],["created","Dibuat",x=>fmt(x.created)],["x","",x=>`<button class="btn bad sm" data-del="${x.id}">Hapus</button>`]],{per:20});
  $("#rt").onchange=async e=>{const id=e.target.dataset.u;if(!id)return;try{await api("/rules/"+id,"PATCH",{action:e.target.value});toast("Diubah")}catch(x){fail(x)}};
  $("#rt").onclick=async e=>{const id=e.target.dataset.del;if(!id||!confirm("Hapus aturan ini?"))return;try{await api("/rules/"+id,"DELETE");go("perms")}catch(x){fail(x)}}},
async automations(){const w=await api("/workflows");
  $("#content").innerHTML=`<form id="wf" class="card"><h3>Jadwal baru</h3><p class="hint">Contoh jadwal: <code>daily 07:00</code>, <code>every 2h</code>, <code>mon,thu 09:00</code>.</p>
  <div class="tools"><input id="ws" placeholder="Jadwal" required size="16"><input id="wp" placeholder="Perintah untuk agent" style="flex:1;min-width:240px" required>
  <label class="ck"><input type="checkbox" id="wa"> boleh mengubah file</label><label class="ck"><input type="checkbox" id="wsh"> boleh shell</label><button class="btn pri">Tambah</button></div></form><div class="card" id="wt"></div>`;
  const draw=items=>table($("#wt"),items,[["id","#"],["schedule","Jadwal"],["prompt","Perintah",r=>esc((r.prompt||r.kind).slice(0,90))],["model","Model",r=>esc(r.model||"utama")],["next_ts","Berikutnya",r=>r.running_since?`<span class="s-running">⏳ Sedang dikerjakan sejak ${hm(r.running_since)}</span>`:fmt(r.next_ts)],
    ["enabled","Aktif",r=>`<input type="checkbox" data-w="${r.id}" ${r.enabled?"checked":""}>`],["run","",r=>`<div class="tools"><button class="btn sm" data-run="${r.id}">Jalankan</button><button class="btn bad sm" data-del="${r.id}">Hapus</button></div>`]],{filters:[["kind","Jenis",["prompt","company"]]]});
  // tanda "sedang dikerjakan": tabel digambar ulang hanya bila statusnya berubah
  const sig=items=>JSON.stringify(items.map(j=>[j.id,j.running_since]));let last=sig(w.items);draw(w.items);
  clearInterval(timer);timer=setInterval(async()=>{if(page!=="automations"||$("#wt").contains(document.activeElement))return;
    try{const n=await api("/workflows");if(sig(n.items)!==last){last=sig(n.items);draw(n.items)}}catch(e){}},5000);
  $("#wt").onclick=async e=>{const t=e.target;try{if(t.dataset.w)await api("/workflows/"+t.dataset.w,"PATCH",{enabled:t.checked});
    if(t.dataset.run){await api(`/workflows/${t.dataset.run}/run`,"POST",{});toast("Dijalankan; hasilnya masuk ke Chat ⏰ Hasil jadwal.")}
    if(t.dataset.del&&confirm(`Hapus jadwal #${t.dataset.del}?`)){await papi("/jobs/delete",{id:+t.dataset.del});go("automations")}}catch(x){fail(x)}};
  $("#wf").onsubmit=async e=>{e.preventDefault();try{const r=await api("/workflows","POST",{schedule:$("#ws").value,prompt:$("#wp").value,allow_actions:$("#wa").checked,allow_shell:$("#wsh").checked});toast(r.info);go("automations")}catch(x){fail(x)}}},
async agents(){const s=await papi("/status");
  if(!s.company){$("#content").innerHTML=`<div class="card"><h3>Mode perusahaan mati</h3><p class="hint">Mode perusahaan menjalankan CEO dan divisi (mis. marketing, CS) yang bekerja dalam siklus. Menyalakannya mengubah <code>ARVE_COMPANY=1</code> lalu me-restart agent.</p><button class="btn pri" id="con">Nyalakan mode perusahaan</button></div>`;
    $("#con").onclick=async()=>{try{await papi("/env",{key:"ARVE_COMPANY",value:"1"});await papi("/restart",{});toast("Restart… muat ulang halaman dalam ±15 detik.")}catch(x){fail(x)}};return}
  tabs($("#content"),[["div","Divisi"],["profile","Profil perusahaan"],["cycle","Siklus & jadwal"],["cfg","Setelan & izin otomatis"]],async(k,el)=>{el.innerHTML='<div class="empty">Memuat…</div>';
   try{const c=await papi("/company");
    if(k==="div"){const a=await api("/agents");
      el.innerHTML=`<form id="nf" class="card tools"><input id="nn" placeholder="nama divisi baru, mis. cs" required><input id="nt" placeholder="Judul, mis. Divisi Customer Service" style="flex:1"><button class="btn pri">Tambah divisi</button></form>
      <div class="split" style="margin-top:16px"><div class="card" id="at"></div><div class="detail" id="ad"><span class="ph">Pilih divisi.</span></div></div>`;
      $("#nf").onsubmit=async e=>{e.preventDefault();const n=$("#nn").value.trim();try{await papi("/company/role",{name:n,text:`---\ntitle: ${$("#nt").value.trim()||"Divisi "+n}\nmodel:\nskills:\n---\n\n## Tugas\n- `});toast("Divisi ditambahkan");go("agents")}catch(x){fail(x)}};
      const un=Object.fromEntries(c.roles.map(r=>[r.name,r.unfilled]));
      const show=async r=>{try{const d=await api("/agents/"+encodeURIComponent(r.id));
        const tg=(d.tool_groups||[]).map(g=>`<label class="ck" style="display:flex;margin:6px 0"><input type="checkbox" data-g="${esc(g.id)}" ${g.enabled?"checked":""} ${g.locked?"disabled":""}> <b>${esc(g.label)}</b> <span class="k">${esc(g.description)}${g.locked?" · tidak tersedia untuk divisi ini":""}</span></label>`).join("");
        $("#ad").innerHTML=`<div class="row"><h3 style="margin:0">${esc(d.title)}</h3><div class="tools"><button class="btn pri sm" id="asv">Simpan</button>${r.id!=="ceo"?'<button class="btn bad sm" id="adl">Hapus</button>':""}</div></div>
        <div class="card" style="margin-top:12px"><div class="row"><h3 style="margin:0">Alat divisi</h3><button class="btn pri sm" id="atg">Simpan alat</button></div><p class="hint">Centang alat yang boleh dipakai divisi ini. Aksi berisiko tetap minta izinmu.</p><div id="agl">${tg||'<span class="k">Server belum mendukung pengaturan alat.</span>'}</div></div>
        <textarea id="atx" class="code" spellcheck="false" style="margin-top:12px">${esc(d.text)}</textarea>`;
        $("#atg").onclick=async()=>{const t=[...$("#agl").querySelectorAll("input[data-g]:checked")].map(x=>x.dataset.g);if(!t.length)return toast("Pilih minimal satu alat",1);try{await api("/agents/"+encodeURIComponent(r.id),"PATCH",{tools:t});toast("Alat disimpan");show(r)}catch(x){fail(x)}};
        $("#asv").onclick=async()=>{try{await api("/agents/"+encodeURIComponent(r.id),"PATCH",{text:$("#atx").value});toast("Tersimpan");show(r)}catch(x){fail(x)}};
        if($("#adl"))$("#adl").onclick=async()=>{if(!confirm(`Hapus divisi ${r.id}?`))return;try{await papi("/company/role/delete",{name:r.id});go("agents")}catch(x){fail(x)}}}catch(x){fail(x)}};
      table($("#at"),a.items,[["id","Divisi"],["title","Nama"],["tools","Alat",r=>esc((r.tools||[]).length+" kelompok")],["model","Model",r=>esc(r.model||"utama")],["u","",r=>un[r.id]?'<span class="pill s-pending">belum diisi</span>':""]],{onRow:show})}
    if(k==="profile")editor(el,{title:"Profil perusahaan",hint:"Dibaca CEO dan semua divisi: bisnis, produk, target, gaya bahasa.",text:c.profile,save:t=>papi("/company/profile",{text:t})});
    if(k==="cycle"){el.innerHTML=`<div class="card"><h3>Status</h3><pre>${esc(c.status)}</pre></div>
      <div class="card"><h3>Jalankan siklus sekarang</h3><p class="hint">CEO membagi pekerjaan ke divisi. Laporan muncul di Ringkasan (dan Telegram).</p><div class="tools"><input id="ci" placeholder="Instruksi tambahan (opsional)" style="flex:1"><button class="btn pri" id="crun">Jalankan</button></div></div>
      <div class="card"><h3>Jadwal siklus</h3><div class="feed">${c.schedule.map(j=>`<div>#${j.id} <b>${esc(j.schedule)}</b> · ${j.enabled?'<span class="s-ok">aktif</span>':'<span class="k">mati</span>'} · berikutnya ${esc(j.next)}</div>`).join("")||'<div class="k">Belum dijadwalkan.</div>'}</div>
      <div class="tools" style="margin-top:12px"><input id="csc" placeholder="mis. daily 08:00" size="18"><button class="btn pri" id="cset">Atur jadwal</button><button class="btn bad" id="cstop">Hentikan jadwal</button></div></div>`;
      $("#crun").onclick=async()=>{try{toast((await papi("/company/run",{instruction:$("#ci").value})).info)}catch(x){fail(x)}};
      $("#cset").onclick=async()=>{if(!$("#csc").value.trim())return toast("Isi jadwal dulu",1);try{toast((await papi("/company/schedule",{schedule:$("#csc").value.trim()})).info);go("agents")}catch(x){fail(x)}};
      $("#cstop").onclick=async()=>{try{toast((await papi("/company/schedule",{schedule:""})).info);go("agents")}catch(x){fail(x)}}}
    if(k==="cfg")editor(el,{title:"settings.json",hint:"Setelan mode perusahaan, termasuk izin otomatis per divisi. Harus JSON valid.",text:c.settings,save:t=>papi("/company/settings",{text:t})});
   }catch(x){el.innerHTML=`<div class="empty s-failed">${esc(x.message)}</div>`}})},
async router(){
  $("#content").innerHTML=`<div class="card"><h3>Penyedia</h3><p class="hint" id="rst">…</p><div class="list" id="rp"></div></div>
  <div class="card"><h3>Combo</h3><p class="hint">Model dicoba dari atas. Kena limit, galat, atau terlalu lambat: pindah ke bawahnya.</p><div class="list" id="rc"></div>
  <div class="tools" style="margin-top:12px"><input id="cn" placeholder="nama combo, mis. kerja" size="20"><select id="cp"></select><input id="cm" list="cml" placeholder="model (cari atau ketik)" style="flex:1"><datalist id="cml"></datalist><button class="btn" id="cadd">Tambah model</button></div>
  <p class="k" id="cerr"></p><div class="list" id="cs"></div>
  <div class="tools" style="margin-top:10px"><button class="btn pri" id="csv">Simpan combo</button><button class="btn" id="cnew">Kosongkan</button></div></div>
  <div class="card"><h3>Aplikasi luar</h3><p class="hint" id="xst">…</p><div class="list" id="xk"></div>
  <div class="tools" style="margin-top:10px"><input id="xn" placeholder="nama aplikasi, mis. cursor" size="22"><input id="xt" type="number" min="1" placeholder="token per hari (200000)"><button class="btn" id="xadd">Buat key</button></div>
  <p class="k" id="xnew" style="word-break:break-all;user-select:all"></p></div>`;
  let data=null,sel=[];
  const test=async(m,el)=>{el.textContent="menguji…";el.className="k";
    try{const r=await papi("/router/test",{model:m});el.textContent=(r.ok?"✅ ":"❌ ")+r.info}catch(x){el.textContent="❌ "+x.message}};
  const drawSel=()=>{$("#cs").innerHTML=sel.map((m,i)=>`<div class="li"><span>${i+1}. ${esc(m)} <span class="k" data-o="${i}"></span></span><span class="tools"><button class="btn sm" data-t="${i}">Tes</button><button class="btn sm" data-u="${i}" title="Naikkan">↑</button><button class="btn bad sm" data-x="${i}">Lepas</button></span></div>`).join("")||'<div class="empty">Belum ada model dipilih.</div>';
    $("#cs").querySelectorAll("[data-t]").forEach(b=>b.onclick=()=>test(sel[b.dataset.t],$(`#cs [data-o="${b.dataset.t}"]`)));
    $("#cs").querySelectorAll("[data-u]").forEach(b=>b.onclick=()=>{const i=+b.dataset.u;if(i){[sel[i-1],sel[i]]=[sel[i],sel[i-1]];drawSel()}});
    $("#cs").querySelectorAll("[data-x]").forEach(b=>b.onclick=()=>{sel.splice(+b.dataset.x,1);drawSel()})};
  const act=async body=>{try{toast((await papi("/router/combo",body)).info.split("\n")[0]);await load()}catch(x){fail(x)}};
  const list=async()=>{const p=$("#cp").value;$("#cm").value="";$("#cml").innerHTML="";$("#cerr").textContent="";
    try{const r=await api_models(p);if($("#cp").value!==p)return;$("#cml").innerHTML=r.models.map(m=>`<option value="${esc(m)}">`).join("");$("#cerr").textContent=r.error||""}catch(x){fail(x)}};
  const api_models=p=>papi("/router/models?provider="+encodeURIComponent(p));
  const load=async()=>{data=await papi("/router");
    $("#rst").textContent=data.router.running?"Router aktif di "+data.router.url+" (kunci: ARVE_ROUTER_KEY di .env)":"Router belum menyala; combo tetap jalan dengan cara bawaan.";
    $("#rp").innerHTML=data.providers.map(p=>`<div class="li"><span><b>${esc(p.name)}</b> <span class="k">${p.login?"login aktif":p.keys?p.keys+" key":p.ready?"siap":"belum diisi"}${p.login_command&&!p.login?" · login di server: "+esc(p.login_command):""}</span></span>
      <span class="tools"><span class="pill ${p.ready?"s-ok":""}">${p.ready?"siap":"-"}</span>${p.web_key?`<button class="btn sm" data-k="${esc(p.env)}" data-n="${p.keys}">${p.keys?"Tambah/ganti key":"Isi API key"}</button>`:""}</span></div>`).join("");
    $("#rp").querySelectorAll("[data-k]").forEach(b=>b.onclick=async()=>{let key=b.dataset.k;
      const n=prompt("Key ke berapa? 1 = utama, 2 sampai 5 = cadangan saat kena limit",String(Math.min(+b.dataset.n+1,5)));if(!n)return;if(+n>1)key+="_"+(+n);
      const v=prompt("Tempel "+key+":");if(!v)return;try{toast((await papi("/router/key",{key,value:v})).info);await load()}catch(x){fail(x)}});
    const names=Object.keys(data.combos).sort();
    $("#rc").innerHTML=names.map(n=>`<div class="li"><span><b>${esc(n)}</b> ${n===data.active?'<span class="pill s-ok">dipakai</span>':""}<br><span class="k">${data.combos[n].map(esc).join(" → ")}</span></span><span class="tools"><button class="btn sm" data-use="${esc(n)}">Pakai</button><button class="btn sm" data-ed="${esc(n)}">Ubah</button><button class="btn bad sm" data-del="${esc(n)}">Hapus</button></span></div>`).join("")||'<div class="empty">Belum ada combo.</div>';
    $("#rc").querySelectorAll("[data-use]").forEach(b=>b.onclick=()=>act({action:"use",name:b.dataset.use}));
    $("#rc").querySelectorAll("[data-ed]").forEach(b=>b.onclick=()=>{$("#cn").value=b.dataset.ed;sel=[...data.combos[b.dataset.ed]];drawSel()});
    $("#rc").querySelectorAll("[data-del]").forEach(b=>b.onclick=()=>{if(confirm(`Hapus combo ${b.dataset.del}?`))act({action:"delete",name:b.dataset.del})});
    $("#xst").textContent=data.external.enabled?`Aktif di ${location.origin}/v1 (wajib https). Model = nama combo.`:"Mati. Nyalakan di server: arve apikey on, lalu arve restart.";
    $("#xk").innerHTML=data.external.keys.map(k=>`<div class="li"><span><b>${esc(k.name)}</b> <span class="k">hari ini ${num(k.tokens_today)} / ${num(k.daily_tokens)} token · ${k.requests_today} permintaan</span></span><button class="btn bad sm" data-rv="${esc(k.name)}">Cabut</button></div>`).join("")||'<div class="empty">Belum ada key.</div>';
    $("#xk").querySelectorAll("[data-rv]").forEach(b=>b.onclick=async()=>{if(!confirm(`Cabut key ${b.dataset.rv}?`))return;try{await papi("/router/apikey",{action:"revoke",name:b.dataset.rv});await load()}catch(x){fail(x)}});
    if(!$("#cp").value){$("#cp").innerHTML=data.providers.map(p=>`<option>${esc(p.name)}</option>`).join("");const r=data.providers.find(p=>p.ready);if(r)$("#cp").value=r.name;list()}};
  $("#cp").onchange=list;
  $("#cadd").onclick=()=>{const m=$("#cm").value.trim();const e=m?$("#cp").value+":"+m:$("#cp").value;if(sel.includes(e))return toast("Sudah dipilih",1);sel.push(e);$("#cm").value="";drawSel()};
  $("#csv").onclick=()=>{const n=$("#cn").value.trim();if(!n||!sel.length)return toast("Isi nama dan pilih minimal satu model",1);act({action:"save",name:n,members:sel})};
  $("#cnew").onclick=()=>{sel=[];$("#cn").value="";drawSel()};
  $("#xadd").onclick=async()=>{try{const r=await papi("/router/apikey",{action:"add",name:$("#xn").value.trim(),daily_tokens:$("#xt").value});$("#xnew").textContent="Simpan sekarang, hanya tampil sekali: "+r.key;$("#xn").value="";await load()}catch(x){fail(x)}};
  drawSel();await load()},
async model(){
  $("#content").innerHTML=`<div class="card"><h3>Model aktif</h3><p class="hint" id="cur">…</p>
  <div class="tools"><select id="mp" title="Provider"></select><input id="mq" class="q" placeholder="Cari model…" style="flex:1"><input id="mm" placeholder="atau ketik ID model" size="26"><button class="btn pri" id="msv">Pakai model ini</button></div>
  <p class="k" id="merr"></p><div class="list" id="ml" style="max-height:55vh;overflow:auto;margin-top:8px"></div></div>`;
  let data=null;
  const draw=()=>{const q=$("#mq").value.toLowerCase();const ms=data.models.filter(m=>m.toLowerCase().includes(q)).slice(0,200);
    $("#ml").innerHTML=ms.map(m=>`<div class="li ${m===data.current?"on":""}" data-m="${esc(m)}"><span>${esc(m)}</span>${m===data.current?'<span class="pill s-ok">aktif</span>':""}</div>`).join("")||'<div class="empty">Tidak ada model.</div>';
    $("#ml").querySelectorAll(".li").forEach(d=>d.onclick=()=>{$("#mm").value=d.dataset.m})};
  const load=async()=>{data=await papi("/models");$("#cur").innerHTML=`<b>${esc(data.provider)}</b> / ${esc(data.current)} <span class="k">· ganti provider di kiri, lalu pilih model</span>`;
    $("#mp").innerHTML=data.providers.map(p=>`<option ${p===data.provider?"selected":""}>${esc(p)}</option>`).join("");$("#merr").textContent=data.error||"";draw()};
  $("#mq").oninput=draw;
  $("#msv").onclick=async()=>{const prov=$("#mp").value,m=$("#mm").value.trim();if(!m&&prov===data.provider)return toast("Pilih model dulu",1);
    try{const r=await papi("/model",{provider:prov,model:m});toast("Model sekarang "+r.model);ST.model=r.model;chip();$("#mm").value="";await load()}catch(x){fail(x)}};
  await load()},
async skills(){const s=await papi("/skills");
  $("#content").innerHTML=`<form id="sf" class="card tools"><input id="sn" placeholder="nama skill baru, mis. tulis-caption" required size="30"><button class="btn pri">Buat skill</button><span class="k">Disimpan di ~/.arve/skills/NAMA/SKILL.md</span></form>
  <div class="split" style="margin-top:16px"><div class="card" id="st"></div><div class="detail" id="sd" style="white-space:normal"><span class="ph">Pilih skill.</span></div></div>`;
  const open=(name,text,own)=>{sheet($("#sd"));$("#sd").innerHTML=`<div class="row"><h3 style="margin:0">${esc(name)}</h3><div class="tools"><button class="btn pri sm" id="ssv">Simpan</button>${own?'<button class="btn bad sm" id="sdl">Hapus</button>':""}</div></div><textarea id="stx" class="code" spellcheck="false" style="margin-top:12px">${esc(text)}</textarea>`;
    $("#ssv").onclick=async()=>{try{await papi("/skill",{name,text:$("#stx").value});toast("Tersimpan");go("skills")}catch(x){fail(x)}};
    if($("#sdl"))$("#sdl").onclick=async()=>{if(!confirm(`Hapus skill ${name}?`))return;try{await papi("/skill/delete",{name});go("skills")}catch(x){fail(x)}}};
  $("#sf").onsubmit=e=>{e.preventDefault();const n=$("#sn").value.trim();open(n,`---\nname: ${n}\ndescription: Kapan skill ini dipakai.\n---\n\nLangkah-langkah:\n1. `,false)};
  table($("#st"),s.skills,[["name","Skill"],["desc","Keterangan",r=>esc((r.desc||"").slice(0,140))]],{onRow:r=>open(r.name,r.text,r.file.includes("/.arve/skills/"))})},
async rules(){
  tabs($("#content"),[["rules","AGENTS.md global"],["memory","Memori agent"],["mcp","mcp.json"]],async(k,el)=>{el.innerHTML='<div class="empty">Memuat…</div>';
    try{const f=await papi("/file?which="+k);
      const H={rules:"Aturan yang selalu dibaca agent di semua proyek.",memory:"Catatan yang diingat agent antar sesi. Boleh dirapikan atau dihapus.",mcp:"Daftar server MCP (JSON). Lebih mudah lewat Setelan → Koneksi; simpan lalu muat ulang MCP."};
      editor(el,{title:{rules:"AGENTS.md",memory:"Memori",mcp:"mcp.json"}[k],hint:H[k],text:f.text,save:t=>papi("/file",{which:k,text:t}),extra:k==="mcp"?'<button class="btn" id="mrl">Muat ulang MCP</button>':""});
      if($("#mrl"))$("#mrl").onclick=async()=>{try{toast((await papi("/mcp/reload",{})).info)}catch(x){fail(x)}}}
    catch(x){el.innerHTML=`<div class="empty s-failed">${esc(x.message)}</div>`}})},
async integrations(){const [c,t]=await Promise.all([api("/connections"),api("/connections/templates")]);
  $("#content").innerHTML=`<div class="card"><h3>Tambah koneksi</h3><p class="hint">Koneksi berjalan di server. Mulai kosong; tambah sendiri GitHub atau server MCP lain. Aksi yang mengubah sesuatu tetap minta izin.</p>
  <form id="cfm" class="tools"><select id="ct">${t.items.map(x=>`<option value="${esc(x.id)}">${esc(x.title)}</option>`).join("")}</select>
  <input id="cn" placeholder="nama (huruf kecil)" size="14"><input id="cu" placeholder="URL" style="flex:1;min-width:220px"><input id="ck" type="password" placeholder="token" size="20" autocomplete="off">
  <button class="btn pri">Tambah</button></form><p class="k" id="ch"></p></div><div class="card" id="it"></div><div class="detail" id="ir" style="margin-top:16px;position:static" hidden></div>`;
  const tp=()=>t.items.find(x=>x.id===$("#ct").value),fill=()=>{const x=tp();$("#cu").value=x.url||"";$("#cn").value=x.type==="report"?x.id:(x.id==="mcp"?"":x.id);
    $("#cn").disabled=x.type==="report";$("#ck").placeholder=x.token_hint||"token";$("#ch").textContent=x.help||""};$("#ct").onchange=fill;fill();
  $("#cfm").onsubmit=async e=>{e.preventDefault();const x=tp();
    try{const r=await api("/connections","POST",{type:x.type,name:$("#cn").value,source:x.id,url:$("#cu").value,token:$("#ck").value,title:x.type==="mcp"&&x.id!=="mcp"?x.title:""});
      toast(r.info);go("integrations")}catch(err){fail(err)}};
  table($("#it"),c.items,[["title","Koneksi"],["type","Jenis",r=>r.type==="mcp"?"MCP":"Laporan"],
    ["status","Status",r=>r.status==="ok"?'<span class="s-ok">tersambung</span>':r.status==="off"?'<span class="k">mati</span>':`<span class="s-failed">${esc(r.error||"gagal")}</span>`],
    ["tools","Tool",r=>r.type==="mcp"?`${r.tools}${r.tools_off?` (${r.tools_off} mati)`:""}`:Object.entries(r.reports).map(([x,d])=>`<button class="btn sm" data-s="${esc(r.id)}" data-r="${esc(x)}">${esc(d)}</button>`).join(" ")],
    ["id","Aksi",r=>`<div class="tools">`+(r.type==="mcp"?`<button class="btn sm" data-tl="${esc(r.id)}">Atur tool</button><button class="btn sm" data-on="${esc(r.id)}" data-v="${r.enabled?0:1}">${r.enabled?"Matikan":"Nyalakan"}</button>`:"")+`<button class="btn bad sm" data-rm="${esc(r.id)}">Hapus</button></div>`]],{per:20});
  $("#it").onclick=async e=>{const b=e.target.closest("button");if(!b)return;const d=b.dataset;
    try{if(d.r){$("#ir").hidden=false;$("#ir").textContent="Memuat…";$("#ir").scrollIntoView({behavior:"smooth"});$("#ir").textContent=JSON.stringify(await api(`/reports/${d.s}/${d.r}`),null,2);return}
      if(d.rm){if(confirm(`Hapus koneksi ${d.rm}? Token-nya ikut dihapus dari server.`)){await api(`/connections/${d.rm}`,"DELETE");go("integrations")}return}
      if(d.on){await api(`/connections/${d.on}`,"PATCH",{enabled:d.v==="1"});go("integrations");return}
      if(d.tl){const r=await api(`/connections/${d.tl}/tools`);$("#ir").hidden=false;$("#ir").scrollIntoView({behavior:"smooth"});
        $("#ir").innerHTML=`<b>Tool ${esc(d.tl)}</b> <span class="k">(baca = tanpa izin; ubah = selalu minta izin)</span><br>`+(r.items.length?r.items.map(x=>`<label style="display:block;margin:4px 0"><input type="checkbox" data-c="${esc(d.tl)}" data-t="${esc(x.name)}" ${x.enabled?"checked":""}> ${esc(x.name)} <span class="k">${x.readonly?"baca":"ubah"} · ${esc(x.description).slice(0,120)}</span></label>`).join(""):'<span class="k">Belum ada tool (koneksi mati atau gagal).</span>');
        $("#ir").onchange=async ev=>{const cb=ev.target;try{await api(`/connections/${cb.dataset.c}/tools`,"PATCH",{tool:cb.dataset.t,enabled:cb.checked})}catch(err){fail(err);cb.checked=!cb.checked}}}}
    catch(err){fail(err)}}},
async reports(){const [s,b]=await Promise.all([api("/report-sources"),api("/report-inbox?limit=300")]);const url=s.ingest_url;
  $("#content").innerHTML=`<div class="card"><h3>Cara memasang di projek</h3><p class="hint">Projek yang <b>mengirim</b> ringkasan ke agent. Agent tidak masuk ke projek, dan projek tidak bisa membaca apa pun dari agent.</p>
  <ol class="k" style="line-height:1.8;margin:8px 0 0 18px;padding:0"><li>Buat token di bawah, satu per projek. Token hanya tampil sekali.</li>
  <li>Isi di .env projek: <code>ARVE_AGENT_REPORT_URL=${esc(url)}</code> dan <code>ARVE_AGENT_REPORT_TOKEN=&lt;token&gt;</code>.</li>
  <li>Projek mengirim <code>POST</code> JSON berisi <code>kind</code>, <code>period</code>, dan <code>data</code> (angka agregat, tanpa data pribadi pelanggan), misalnya tiap malam.</li>
  <li>Uji dengan contoh curl yang muncul setelah token dibuat. Jawaban <code>202</code> berarti diterima dan laporannya muncul di tabel bawah.</li>
  <li>Minta agent menganalisis, atau buat jadwal mingguan di Tugas → Jadwal, misalnya: "Tiap Senin 08.00 analisis laporan arvepos minggu lalu".</li></ol>
  <p class="k" style="margin-top:8px">Panduan lengkap dengan contoh Go, PHP/Laravel, Node, Python, tanda tangan HMAC, dan keamanan: <code>docs/REPORT_INGEST.md</code> di repo arve-agent. Terminal: <code>arve laporan</code>.</p></div>
  <div class="card"><h3>Tambah projek</h3><form id="rf" class="tools"><input id="rn" placeholder="nama (mis. arvepos)" size="18"><input id="rt" placeholder="judul (mis. ARVEPoS)" size="22"><button class="btn pri">Buat token</button></form><div id="rk"></div></div>
  <div class="card"><h3>Projek pengirim</h3><div id="rs"></div></div><div class="card"><h3>Laporan diterima</h3><div id="ri"></div></div><div class="detail" id="rd" style="margin-top:16px;position:static" hidden></div>`;
  const shown=(r,what)=>{const curl=`curl -sS -X POST '${r.ingest_url}' \\\n  -H 'Authorization: Bearer ${r.token}' \\\n  -H 'Content-Type: application/json' \\\n  -d '{"kind":"daily_summary","period":{"start":"2026-01-01","end":"2026-01-01"},"currency":"IDR","data":{"transactions":0,"net":0}}'`;
    $("#rk").innerHTML=`<div class="detail" style="position:static;margin-top:12px"><b>${esc(what)} ${esc(r.source.name)}</b> · simpan sekarang, token ini tidak ditampilkan lagi.<pre id="rtk" style="margin-top:8px">ARVE_AGENT_REPORT_URL=${esc(r.ingest_url)}\nARVE_AGENT_REPORT_TOKEN=${esc(r.token)}</pre><button class="btn sm" id="rcp" style="margin-top:8px">Salin .env</button><p class="k" style="margin-top:12px">Uji kirim dari server projek:</p><pre>${esc(curl)}</pre></div>`;
    $("#rcp").onclick=()=>navigator.clipboard.writeText($("#rtk").textContent).then(()=>toast("Tersalin"),()=>toast("Salin manual",1))};
  $("#rf").onsubmit=async e=>{e.preventDefault();try{const r=await api("/report-sources","POST",{name:$("#rn").value.trim(),title:$("#rt").value.trim()});shown(r,"Token baru untuk");
    table($("#rs"),(await api("/report-sources")).items,cols)}catch(x){fail(x)}};
  const cols=[["name","Projek",r=>`<b>${esc(r.title||r.name)}</b> <span class="k">${esc(r.name)}</span>`],["active","Status",r=>r.active?`<span class="s-ok">aktif</span> <span class="k">…${esc(r.token_hint)}</span>`:'<span class="k">dicabut</span>'],
    ["received","Kiriman",r=>num(r.received)],["last_ts","Terakhir",r=>fmt(r.last_ts)],
    ["x","Aksi",r=>`<div class="tools"><button class="btn sm" data-rot="${esc(r.name)}">${r.active?"Ganti token":"Aktifkan lagi"}</button>${r.active?`<button class="btn sm" data-rev="${esc(r.name)}">Cabut</button>`:""}<button class="btn bad sm" data-del="${esc(r.name)}">Hapus</button></div>`]];
  table($("#rs"),s.items,cols,{search:false});
  $("#rs").onclick=async e=>{const d=(e.target.closest("button")||{}).dataset||{};
    try{if(d.rot){if(!confirm(`Buat token baru untuk ${d.rot}? Token lama langsung tidak berlaku.`))return;shown(await api(`/report-sources/${d.rot}/rotate`,"POST",{}),"Token baru untuk");table($("#rs"),(await api("/report-sources")).items,cols,{search:false})}
      if(d.rev){if(!confirm(`Cabut token ${d.rev}? Projek tidak bisa mengirim lagi; laporan lama tetap ada.`))return;await api(`/report-sources/${d.rev}`,"DELETE");go("reports")}
      if(d.del){if(!confirm(`Hapus ${d.del} beserta SEMUA laporannya?`))return;await api(`/report-sources/${d.del}?purge=1`,"DELETE");go("reports")}}catch(x){fail(x)}};
  table($("#ri"),b.items,[["source","Projek"],["kind","Jenis"],["period_end","Periode",r=>r.period_start===r.period_end?esc(r.period_end):`${esc(r.period_start)} – ${esc(r.period_end)}`],
    ["received_ts","Diterima",r=>fmt(r.received_ts)],["size","Ukuran",r=>size(r.size)]],
    {filters:[["source","Projek",[...new Set(b.items.map(x=>x.source))]],["kind","Jenis",[...new Set(b.items.map(x=>x.kind))]]],per:20,
     onRow:async r=>{$("#rd").hidden=false;$("#rd").textContent="Memuat…";$("#rd").scrollIntoView({behavior:"smooth"});try{$("#rd").textContent=JSON.stringify((await api("/report-inbox/"+r.id)).report,null,2)}catch(x){fail(x)}}})},
async usage(){const [s,h]=await Promise.all([api("/usage/summary"),api("/usage/history?days=60")]);
  $("#content").innerHTML=`<div class="grid"><div class="card stat"><div class="k">Hari ini</div><div class="v">${num(s.today_total)}</div><div class="f">batas ${s.limits.daily_tokens?num(s.limits.daily_tokens):"tanpa batas"}</div></div>
  <div class="card stat"><div class="k">Bulan ini</div><div class="v">${num(s.month_total)}</div><div class="f">batas ${s.limits.monthly_tokens?num(s.limits.monthly_tokens):"tanpa batas"}</div></div>
  <div class="card stat"><div class="k">Panggilan bulan ini</div><div class="v">${num(s.month.calls)}</div></div></div>
  <div class="card"><h3>60 hari terakhir</h3>${bars(h.items)}</div><div class="card"><h3>Per model</h3><div id="um"></div></div>`;
  table($("#um"),s.by_model||[],[["model","Model"],["provider","Provider"],["tokens_in","Masuk",r=>num(r.tokens_in)],["tokens_out","Keluar",r=>num(r.tokens_out)],["calls","Panggilan",r=>num(r.calls)]])},
async logs(){const l=await papi("/logs");const jobs=Object.keys(l.jobs);
  tabs($("#content"),[["act","Aktivitas"],["co","Perusahaan"],["jobs","Log jadwal"],["use","Pemakaian token"]],(k,el)=>{
    if(k==="act")el.innerHTML=`<div class="card"><div class="feed">${l.activity.map(a=>`<div>${esc(a)}</div>`).join("")||'<div class="empty">Belum ada aktivitas.</div>'}</div></div>`;
    if(k==="co")el.innerHTML=`<div class="card"><pre>${esc(l.company||"Belum ada log perusahaan.")}</pre></div>`;
    if(k==="use")el.innerHTML=`<div class="card"><pre>${esc(l.usage)}</pre></div>`;
    if(k==="jobs"){el.innerHTML=jobs.length?`<div class="card"><select id="jl">${jobs.map(j=>`<option>${esc(j)}</option>`).join("")}</select><pre id="jp" style="margin-top:12px"></pre></div>`:'<div class="card empty">Belum ada log jadwal.</div>';
      if(jobs.length){const sh=()=>$("#jp").textContent=l.jobs[$("#jl").value]||"(kosong)";$("#jl").onchange=sh;sh()}}})},
async audit(){const a=await api("/audit?limit=500");
  $("#content").innerHTML='<div class="card" id="lt"></div>';
  table($("#lt"),a.items,[["ts","Waktu",r=>fmt(r.ts)],["actor","Oleh"],["action","Aksi"],["target","Target"],["detail","Detail",r=>esc(JSON.stringify(r.detail)).slice(0,200)]],
   {filters:[["action","Aksi",[...new Set(a.items.map(x=>x.action))]]],per:25})},
async settings(){const [s,t,e,p,sec,pu]=await Promise.all([api("/settings"),api("/auth/tokens"),papi("/env"),papi("/status"),api("/auth/security"),api("/push/config")]);
  $("#content").innerHTML=`<div class="grid">
  <div class="card"><h3>Izin tulis file</h3><p class="hint">Selama 10 menit agent boleh menulis file tanpa bertanya. Shell tetap ditanya.</p><button class="btn ${p.grant?"bad":"pri"}" id="gr">${p.grant?"Cabut izin (aktif)":"Beri izin 10 menit"}</button></div>
  <div class="card"><h3>Mode perusahaan</h3><p class="hint">CEO + divisi. Mengubah ARVE_COMPANY lalu restart.</p><button class="btn" id="cm">${p.company?"Matikan mode perusahaan":"Nyalakan mode perusahaan"}</button></div>
  <div class="card"><h3>Restart agent</h3><p class="hint">Perlu setelah mengubah .env. Hidup lagi dalam ±10 detik.</p><button class="btn bad" id="rs">Restart</button></div></div>
  <div class="card"><h3>Keamanan login</h3><p class="hint">Diatur lewat SSH di server, supaya login panel saja tidak cukup untuk mengubahnya.</p>
  <p style="margin:0 0 6px"><span class="dot ${sec.two_factor?"":"bad"}" style="display:inline-block"></span> Kode autentikator ${sec.two_factor?"aktif":"mati. Nyalakan: <code>arve 2fa on</code>"}</p>
  <p style="margin:0"><span class="dot ${sec.password_short?"bad":""}" style="display:inline-block"></span> ${sec.password_short?"Password kurang dari 16 karakter. Ganti: <code>arve panel-password</code>":"Password disimpan sebagai hash. Ganti: <code>arve panel-password</code>"}</p></div>
  <form id="pf" class="card"><h3>Notifikasi HP (Firebase)</h3><p class="hint">${pu.enabled?`Aktif · project <code>${esc(pu.project_id)}</code> · ${pu.devices} HP terdaftar`:"Mati. Pasang dengan dua file dari Firebase."} Kunci hanya bisa diisi, tidak pernah bisa dilihat lagi.</p>
  ${pu.openssl?"":'<p class="hint">Server belum punya openssl: <code>sudo apt install openssl</code></p>'}
  <div class="grid"><div><label class="k">Kunci service account (.json)</label><input type="file" id="pks" accept=".json,application/json" style="width:100%;margin-top:4px"></div>
  <div><label class="k">google-services.json</label><input type="file" id="pkg" accept=".json,application/json" style="width:100%;margin-top:4px"></div>
  <div><label class="k">Password panel (sekali lagi)</label><input type="password" id="pkp" autocomplete="current-password" style="width:100%;margin-top:4px"></div>
  ${sec.two_factor?'<div><label class="k">Kode autentikator</label><input id="pkc" inputmode="numeric" autocomplete="one-time-code" maxlength="6" style="width:100%;margin-top:4px"></div>':""}</div><br>
  <button class="btn pri">${pu.enabled?"Ganti":"Pasang"}</button> ${pu.enabled?'<button type="button" class="btn" id="pkt">Kirim notifikasi uji</button> <button type="button" class="btn bad" id="pkx">Matikan</button>':""}</form>
  <div class="card"><h3>Model & routing</h3><p class="hint">${esc(s.provider)} / ${esc(s.model)} · mode izin ${esc(s.approval_mode)}. Ganti di Setelan → Model dan pemakaian.</p><div class="k">${Object.entries(s.routing.workloads).map(([k,v])=>`${esc(k)}: ${esc(v)}`).join(" · ")}</div></div>
  <form id="sf" class="card"><h3>Setelan langsung berlaku</h3><p class="hint">Tidak perlu restart.</p><div class="grid">${Object.entries(s.editable).map(([k,v])=>`<div><label class="k">${esc(k)}</label><input name="${esc(k)}" value="${esc(v)}" style="width:100%;margin-top:4px"></div>`).join("")}</div><br><button class="btn pri">Simpan</button></form>
  <div class="card"><h3>File .env</h3><p class="hint">${esc(e.file)} · nilai rahasia disamarkan dan tidak pernah dikirim ke browser. Perubahan berlaku setelah Restart. Setelan keamanan dan alamat server hanya lewat SSH (<code>arve config</code>).</p><div id="ev"></div></div>
  <div class="card"><h3>Perangkat yang login</h3><p class="hint">Token API aplikasi Android dan klien lain. Semua token juga dicabut otomatis saat password panel diganti.</p><button class="btn bad sm" id="tka">Cabut semua</button><div id="tk"></div></div>`;
  $("#gr").onclick=async()=>{try{toast((await papi("/grant",{on:!p.grant})).info);go("settings")}catch(x){fail(x)}};
  $("#cm").onclick=async()=>{if(!confirm("Ubah mode perusahaan dan restart agent?"))return;try{await papi("/env",{key:"ARVE_COMPANY",value:p.company?"0":"1"});await papi("/restart",{});toast("Restart… muat ulang halaman dalam ±15 detik.")}catch(x){fail(x)}};
  $("#rs").onclick=async()=>{if(!confirm("Restart agent sekarang?"))return;try{toast((await papi("/restart",{})).info)}catch(x){fail(x)}};
  const pkAuth=()=>({password:$("#pkp").value,code:$("#pkc")?$("#pkc").value:""});
  $("#pf").onsubmit=async ev=>{ev.preventDefault();const a=$("#pks").files[0],g=$("#pkg").files[0];if(!a||!g)return toast("Pilih kedua file dulu",1);if(!$("#pkp").value)return toast("Isi password panel",1);
    try{const r=await api("/push/setup","POST",{...pkAuth(),service_account:await a.text(),google_services:await g.text()});toast(r.warning||"Firebase terpasang. Buka aplikasi di HP dan izinkan notifikasi.",!!r.warning);go("settings")}catch(x){fail(x)}};
  if($("#pkt"))$("#pkt").onclick=async()=>{try{const r=await api("/push/test","POST",{});toast("Terkirim ke "+r.sent+" HP")}catch(x){fail(x)}};
  if($("#pkx"))$("#pkx").onclick=async()=>{if(!$("#pkp").value)return toast("Isi password panel (dan kode) dulu",1);if(!confirm("Matikan notifikasi HP dan hapus kuncinya dari server?"))return;try{await api("/push/setup","DELETE",pkAuth());toast("Notifikasi HP dimatikan");go("settings")}catch(x){fail(x)}};
  $("#sf").onsubmit=async ev=>{ev.preventDefault();const b={};new FormData($("#sf")).forEach((v,k)=>{if(v!==s.editable[k])b[k]=v});if(!Object.keys(b).length)return toast("Tidak ada yang berubah");try{await api("/settings","PATCH",b);toast("Tersimpan")}catch(x){fail(x)}};
  table($("#ev"),e.env,[["key","Kunci",r=>`<code>${esc(r.key)}</code>`],["value","Nilai",r=>r.set?esc(r.value):'<span class="k">kosong</span>'],["x","",r=>r.locked?'<span class="k">lewat SSH</span>':`<button class="btn sm" data-k="${esc(r.key)}" data-s="${r.secret?1:""}">Ubah</button>`]],{per:20});
  $("#ev").onclick=async ev=>{const k=ev.target.dataset.k;if(!k)return;const v=prompt(`Nilai baru untuk ${k}`+(ev.target.dataset.s?" (rahasia; kosongkan untuk menghapus)":""),"");if(v===null)return;
    try{toast((await papi("/env",{key:k,value:v})).info);go("settings")}catch(x){fail(x)}};
  table($("#tk"),t.items,[["label","Perangkat"],["created_ts","Dibuat",r=>fmt(r.created_ts)],["last_used_ts","Terakhir",r=>fmt(r.last_used_ts)],["x","",r=>`<button class="btn bad sm" data-t="${r.id}">Cabut</button>`]],{search:false});
  $("#tka").onclick=async()=>{if(!confirm("Keluarkan semua perangkat dan browser lain? Browser ini tetap masuk."))return;try{const r=await api("/auth/tokens","DELETE");toast(r.revoked+" perangkat dikeluarkan");go("settings")}catch(x){fail(x)}};
  $("#tk").onclick=async ev=>{if(ev.target.dataset.t){try{await api("/auth/tokens/"+ev.target.dataset.t,"DELETE")}catch(x){fail(x)}go("settings")}}}};
function chip(){$("#mchip").innerHTML=ST.model?`<span class="dot ${ST.emer?"bad":""}"></span>${esc(ST.model)}`:""}
function stopText(){const b=$("#stopbtn");if(!b)return;b.textContent=ST.emer?"Lanjutkan agent":"Hentikan semua (darurat)";b.className="btn "+(ST.emer?"pri":"bad")}
async function emer(){try{const e=await api("/emergency");ST.emer=e.active;$("#emer").hidden=!e.active;
  $("#emer").innerHTML=e.active?`<span>EMERGENCY STOP AKTIF${e.state.reason?": "+esc(e.state.reason):""}</span><button class="btn sm" id="resume">Lanjutkan agent</button>`:"";
  if($("#resume"))$("#resume").onclick=toggleStop;stopText();chip()}catch(x){}}
async function toggleStop(){const on=!ST.emer;let reason="";if(on){reason=prompt("Alasan emergency stop (boleh kosong):");if(reason===null)return}
  try{await api("/emergency","POST",{active:on,reason})}catch(x){fail(x)}emer()}
async function head(){try{const [s,a,t]=await Promise.all([api("/dashboard/summary"),api("/approvals?status=pending"),api("/tasks?status=review&owner=background&limit=50")]);
  ST.model=s.model;ST.version=s.version;ST.waiting=a.items.length+t.items.length;ST.today=(s.usage||{}).today_total;ST.limit=((s.usage||{}).limits||{}).daily_tokens;chip();nav();loadHist()}catch(x){}}
$("#menu").onclick=()=>drawer(true);
function showLogin(){ST={};$("#app").hidden=true;$("#login").hidden=false;clearInterval(timer)}
$("#lg1").innerHTML=LOGO(38);
$("#lf").onsubmit=async e=>{e.preventDefault();const r=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json","X-Arve":"1"},body:JSON.stringify({password:$("#pw").value,code:$("#otp").value})});
  if(r.ok){$("#pw").value=$("#otp").value="";$("#otpbox").hidden=true;$("#lerr").textContent="";start();return}
  const j=await r.json().catch(()=>({})),first=j.need_code&&$("#otpbox").hidden;
  if(j.need_code){$("#otpbox").hidden=false;$("#otp").value="";$("#otp").focus()}
  $("#lerr").textContent=first?"":j.error||"Gagal masuk"};
let started=false;
async function start(){try{await api("/me")}catch(e){return}$("#login").hidden=true;$("#app").hidden=false;
  if(!started){started=true;setInterval(emer,20000);setInterval(head,30000)}emer();head();go(location.hash.slice(1)||"chat")}
start();
</script></body></html>"""


def _csp(html):
    """Content-Security-Policy tanpa 'unsafe-inline' untuk skrip dan <style>: hanya isi halaman ini (dikunci dengan
    hash SHA-256) yang jalan, jadi skrip sisipan ditolak browser. Atribut style="" masih dipakai dashboard."""
    h = {}
    for tag in ("script", "style"):
        body = html.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
        h[tag] = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
    return (f"default-src 'self'; script-src 'sha256-{h['script']}'; style-src 'sha256-{h['style']}'; "
            "style-src-attr 'unsafe-inline'; img-src data:; object-src 'none'; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'")


CSP = _csp(DASHBOARD_HTML)
