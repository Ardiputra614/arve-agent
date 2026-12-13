"""Halaman admin panel (HTML + CSS + JS dalam satu string).

Teks statis, dipisah dari arve_agent.py agar file utama lebih mudah dibaca. Isinya tidak berubah."""
# flake8: noqa

PANEL_HTML = r"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>ARVE AGENT · Panel</title>
<style>
:root{--bg:#0b1220;--card:#121b2e;--line:#22304d;--tx:#e6ecf7;--mut:#8a9bb8;--acc:#f5c518;--ok:#3ecf8e;--bad:#ff6b6b;--blue:#4c8dff}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--tx)}
header{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:5}
header b{font-size:17px}header .pill{background:var(--acc);color:#111;border-radius:99px;padding:1px 9px;font-size:12px;font-weight:700}
header .sp{flex:1}nav{display:flex;gap:6px;overflow-x:auto;padding:8px 12px;border-bottom:1px solid var(--line);position:sticky;top:53px;background:var(--bg);z-index:4}
nav button{white-space:nowrap}main{max-width:980px;margin:0 auto;padding:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:12px}
h2{font-size:16px;margin:0 0 10px}h3{font-size:14px;margin:12px 0 6px;color:var(--mut)}
button{background:#1d2a45;color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:7px 12px;font:inherit;cursor:pointer}
button.pri{background:var(--acc);color:#111;border-color:var(--acc);font-weight:600}button.ok{background:var(--ok);color:#06210f;border-color:var(--ok)}
button.bad{background:transparent;color:var(--bad);border-color:var(--bad)}button.on{outline:2px solid var(--acc)}button:disabled{opacity:.5}
input,select,textarea{width:100%;background:#0d1628;color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font:inherit}
textarea{min-height:180px;font:13px/1.45 ui-monospace,Menlo,Consolas,monospace}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.row>*{flex:1;min-width:120px}.row>button{flex:0 0 auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.stat{background:#0d1628;border:1px solid var(--line);border-radius:10px;padding:10px}.stat .v{font-size:20px;font-weight:700;overflow-wrap:anywhere}.stat .v.sm{font-size:14px}.stat .k{color:var(--mut);font-size:12px}
.mut{color:var(--mut)}.small{font-size:12px}pre{white-space:pre-wrap;word-break:break-word;margin:0;font:12.5px/1.45 ui-monospace,Menlo,Consolas,monospace}
.list>div{border-top:1px solid var(--line);padding:9px 0}.list>div:first-child{border-top:0}
.msg{padding:9px 11px;border-radius:10px;margin:6px 0;white-space:pre-wrap;word-break:break-word}
.msg.user{background:#1d3a6e;margin-left:15%}.msg.agent{background:#16233c}.msg.tool{background:transparent;border:1px dashed var(--line);color:var(--mut);font:12px ui-monospace,monospace}
.msg.info{color:var(--acc);font-size:13px}#chatbox{max-height:58vh;overflow-y:auto}
.badge{display:inline-block;border-radius:99px;padding:0 8px;font-size:12px;border:1px solid var(--line)}
.b-pending,.b-cancelled{color:#bbb}.b-planning,.b-running{color:var(--blue);border-color:var(--blue)}.b-review,.b-approval_required{color:var(--acc);border-color:var(--acc)}.b-completed{color:var(--ok);border-color:var(--ok)}.b-failed{color:var(--bad);border-color:var(--bad)}
.b-pending{color:var(--acc);border-color:var(--acc)}.b-approved{color:var(--ok)}.b-rejected{color:var(--bad)}
@media(max-width:560px){#hdr{display:none}}#toast{position:fixed;bottom:16px;left:50%;transform:translateX(-50%);background:#24324f;padding:10px 16px;border-radius:10px;display:none;max-width:90vw;z-index:20}
.confirm{border:2px solid var(--acc)}#login{max-width:360px;margin:15vh auto}
</style></head><body>
<div id="login" class="card" style="display:none"><h2>ARVE AGENT · Admin</h2><p class="mut small">Masukkan password panel (ARVE_PANEL_PASSWORD).</p>
<input id="pw" type="password" placeholder="Password" autocomplete="current-password"><p></p><button class="pri" onclick="login()">Masuk</button><p id="lerr" class="small" style="color:var(--bad)"></p></div>
<div id="app" style="display:none">
<header><b>ARVE AGENT</b><span class="pill" id="ver"></span><span class="sp"></span><span class="mut small" id="hdr"></span><a href="/dashboard" class="small" style="margin-right:10px">Dashboard baru</a><button onclick="logout()">Keluar</button></header>
<nav id="nav"></nav><main id="main"></main></div><div id="toast"></div>
<script>
const $=s=>document.querySelector(s);let TAB='dash',TIMER=null,CO=false;const COTABS=['company','tasks','appr'];
const TABS=[['dash','📊 Dashboard'],['chat','💬 Chat'],['company','🏢 Perusahaan'],['tasks','📋 Tugas'],['appr','⏸ Persetujuan'],['jobs','⏰ Jadwal'],['skills','🧩 Skill'],['model','🧠 Model'],['rules','📜 Aturan & Memori'],['config','⚙️ Konfigurasi'],['logs','🗒 Log']];
function el(t,a={},...k){const e=document.createElement(t);for(const[x,y]of Object.entries(a)){if(x.startsWith('on'))e[x]=y;else if(x==='cls')e.className=y;else e.setAttribute(x,y)}for(const c of k.flat()){if(c==null)continue;e.append(c.nodeType?c:document.createTextNode(String(c)))}return e}
function toast(t){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(e._t);e._t=setTimeout(()=>e.style.display='none',3500)}
async function api(p,b){const o=b===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Arve':'1'},body:JSON.stringify(b)};
 const r=await fetch(p,o);let j={};try{j=await r.json()}catch(e){}
 if(r.status===401&&p!=='/api/login'){show(false);throw new Error('login')}
 if(!r.ok){toast('⚠️ '+(j.error||r.status));throw new Error(j.error)}if(j.info)toast(j.info);return j}
function show(on){$('#login').style.display=on?'none':'block';$('#app').style.display=on?'block':'none';if(on)go(TAB)}
async function login(){try{await api('/api/login',{password:$('#pw').value});$('#pw').value='';const s=await api('/api/status');CO=s.company;show(true)}catch(e){$('#lerr').textContent='Password salah atau terlalu banyak percobaan.'}}
$('#pw').addEventListener('keydown',e=>{if(e.key==='Enter')login()});
async function logout(){await api('/api/logout',{});show(false)}
function go(t){TAB=t;clearInterval(TIMER);const n=$('#nav');n.innerHTML='';for(const[k,l]of TABS)if(CO||!COTABS.includes(k))n.append(el('button',{cls:k===t?'on':'',onclick:()=>go(k)},l));$('#main').innerHTML='';VIEWS[t]().catch(e=>{})}
const card=(title,...k)=>el('div',{cls:'card'},title?el('h2',{},title):null,...k);
const btn=(t,f,c='')=>el('button',{cls:c,onclick:f},t);
const area=(v,h)=>{const a=el('textarea');a.value=v||'';if(h)a.style.minHeight=h;return a};
const VIEWS={
async dash(){const s=await api('/api/status');if(CO!==s.company){CO=s.company;return go('dash')}$('#ver').textContent=s.version;$('#hdr').textContent=s.model;
 const u=s.usage_today||{},tot=((u.in||0)+(u.out||0));
 const g=el('div',{cls:'grid'},[['Model',s.model],['Token hari ini',Math.round(tot/1000)+'k'+(s.limit?' / '+Math.round(s.limit/1000)+'k':'')],['Cache hari ini',Math.round((u.cached||0)/1000)+'k'],['Jadwal aktif',s.jobs],...(s.company?[['Tugas terbuka',s.tasks],['Menunggu izin',s.approvals]]:[]),['Mode perusahaan',s.company?'aktif':'mati'],['Telegram',s.telegram?'aktif':'tidak'],['Sandbox shell',s.sandbox?'aktif':'tidak ⚠'],['Uptime',Math.round(s.uptime/3600*10)/10+' jam']].map(([k,v])=>el('div',{cls:'stat'},el('div',{cls:'k'},k),el('div',{cls:'v'+(String(v).length>14?' sm':'')},v))));
 const m=el('div',{cls:'list'},Object.entries(s.mcp).length?Object.entries(s.mcp).map(([n,v])=>el('div',{},n+': '+v)):el('div',{cls:'mut'},'Belum ada integrasi (Buffer/Composio opsional).'));
 const nt=el('div',{cls:'list'},s.notices.length?s.notices.map(n=>el('div',{},el('div',{cls:'mut small'},n.t),el('pre',{},n.text))):el('div',{cls:'mut'},'Belum ada laporan.'));
 const up=s.latest?card('🔔 Versi baru '+s.latest+' tersedia',el('p',{},'Terpasang '+s.version+'. Update mengambil versi terbaru dari GitHub lalu me-restart agent (±1 menit); konfigurasi tetap.'),
  el('div',{cls:'row'},btn('Update sekarang',async(e)=>{const b=e.target;b.disabled=true;b.textContent='Memulai update…';
   try{const r=await api('/api/update',{});b.textContent=r.message;setTimeout(()=>location.reload(),70000)}catch(x){b.disabled=false;b.textContent='Gagal: '+(x.message||x)+' — coba lagi'}},'pri'))):'';
 $('#main').append(up,card('Ringkasan',g),s.unfilled.length?card('✏️ Belum diisi',el('p',{},'Deskripsi berikut masih kosong: '+s.unfilled.join(', ')),btn('Isi di Perusahaan',()=>go('company'),'pri')):'',
  s.approvals?card('⏸ Ada '+s.approvals+' aksi menunggu persetujuanmu',btn('Buka',()=>go('appr'),'pri')):'',
  card('Laporan & notifikasi terbaru',nt),card('Integrasi',m,el('p'),el('div',{cls:'row'},btn('Sambung ulang',async()=>{await api('/api/mcp/reload',{});go('dash')}))));
 TIMER=setInterval(()=>{if(TAB==='dash'&&!document.hidden)go('dash')},20000)},
async chat(){let mode='agent';const box=el('div',{id:'chatbox'}),inp=area('', '70px'),cf=el('div'),st=el('span',{cls:'mut small'});
 const sel=el('select',{},el('option',{value:'agent'},'Agent biasa'),el('option',{value:'ceo'},'CEO (bisa delegasi ke divisi)'));sel.onchange=()=>mode=sel.value;
 const send=btn('Kirim',async()=>{const t=inp.value.trim();if(!t)return;await api('/api/chat',{text:t,mode:sel.value});inp.value='';poll()},'pri');
 inp.placeholder='Tulis tugas… (Ctrl+Enter untuk kirim)';inp.addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey))send.click()});
 $('#main').append(card('Chat dengan agent',el('div',{cls:'row'},sel,btn('Percakapan baru',async()=>{await api('/api/chat/reset',{});poll()})),el('p'),box,cf,el('p'),inp,el('p'),el('div',{cls:'row'},send,st)));
 let last=-1;async function poll(){const c=await api('/api/chat');if(c.log.length!==last){box.innerHTML='';for(const m of c.log)box.append(el('div',{cls:'msg '+m.r},m.t));box.scrollTop=1e9;last=c.log.length}
  st.textContent=c.busy?'⏳ agent bekerja…':'';send.disabled=c.busy;cf.innerHTML='';
  if(c.confirm){const a=ok=>async()=>{await api('/api/chat/confirm',{id:c.confirm.id,ok});poll()};
   cf.append(el('div',{cls:'card confirm'},el('b',{},'Izin diperlukan'),el('pre',{},c.confirm.what),el('p'),el('div',{cls:'row'},btn('✅ Izinkan',a('y'),'ok'),btn('❌ Tolak',a('n'),'bad'),c.confirm.file?btn('📁 File 10 mnt',a('a')):'')))}}
 await poll();TIMER=setInterval(()=>{if(TAB==='chat'&&!document.hidden)poll()},1500)},
async company(){const c=await api('/api/company');const prof=area(c.profile,'220px');
 const run=area('','60px');run.placeholder='Instruksi khusus (opsional), mis. "fokus riset kompetitor minggu ini"';
 const sch=el('input',{placeholder:'daily 08:00'});sch.value=(c.schedule.find(j=>j.enabled)||{}).schedule||'daily 08:00';
 $('#main').append(card('Status',el('pre',{},c.status)),
  card('Jalankan',run,el('p'),el('div',{cls:'row'},btn('▶️ Jalankan siklus sekarang',()=>api('/api/company/run',{instruction:run.value}),'pri')),
   el('h3',{},'Siklus otomatis'),el('div',{cls:'row'},sch,btn('Aktifkan',async()=>{await api('/api/company/schedule',{schedule:sch.value});go('company')},'ok'),btn('Matikan',async()=>{await api('/api/company/schedule',{schedule:''});go('company')},'bad'))),
  card('Profil perusahaan (company.md)',prof,el('p'),btn('Simpan profil',()=>api('/api/company/profile',{text:prof.value}).then(()=>toast('Tersimpan ✓')),'pri')));
 for(const r of c.roles){const t=area(r.text,'260px');$('#main').append(card(`Divisi: ${r.name} — ${r.title}${r.unfilled?' ✏️ belum diisi':''}`,
  el('p',{cls:'mut small'},'Atur model di baris "model:", skill di "skills:", folder repo di "workdir:". Tulis tugas di bawah garis ---.'),t,el('p'),
  el('div',{cls:'row'},btn('Simpan',()=>api('/api/company/role',{name:r.name,text:t.value}).then(()=>toast('Tersimpan ✓')),'pri'),r.name!=='ceo'?btn('Hapus divisi',async()=>{if(confirm('Hapus divisi '+r.name+'?')){await api('/api/company/role/delete',{name:r.name});go('company')}},'bad'):'')))}
 const nn=el('input',{placeholder:'nama divisi baru, mis. cs'}),nt=area('## Tanggung jawab\n- \n\n## Tugas rutin\n- \n\n## Batasan\n- ','160px');
 const st=area(c.settings,'200px');
 $('#main').append(card('Tambah divisi',nn,el('p'),nt,el('p'),btn('Tambah',async()=>{await api('/api/company/role',{name:nn.value.trim(),text:nt.value});go('company')},'pri')),
  card('Izin otomatis (settings.json)',el('p',{cls:'mut small'},'auto_allow = tool yang boleh tanpa izin saat siklus otomatis (shell, Claude CLI, jadwal & skill tidak bisa). Izin tool per divisi ada di baris tools: tiap divisi.'),st,el('p'),btn('Simpan',()=>api('/api/company/settings',{text:st.value}).then(()=>toast('Tersimpan ✓')),'pri')))},
async tasks(){const d=await api('/api/tasks');const t=el('input',{placeholder:'Judul tugas'}),o=el('select',{},d.roles.map(r=>el('option',{value:r},r))),de=el('input',{placeholder:'Detail (opsional)'});
 const list=el('div',{cls:'list'},d.tasks.length?d.tasks.map(x=>{const s=el('select',{},['pending','planning','running','review','completed','approval_required','failed','cancelled'].map(v=>{const op=el('option',{value:v},v);if(v===x.status)op.selected=true;return op}));
  const n=el('input',{placeholder:'catatan'});return el('div',{},el('div',{},el('b',{},'T'+x.id+' '),x.title,' ',el('span',{cls:'badge b-'+x.status},x.status),' ',el('span',{cls:'mut small'},'· '+x.owner+' · '+x.updated)),
  x.detail?el('div',{cls:'mut small'},x.detail):'',x.notes.length?el('pre',{cls:'mut'},x.notes.slice(-3).join('\n')):'',
  el('div',{cls:'row'},s,n,btn('Update',async()=>{await api('/api/tasks/update',{id:x.id,status:s.value,note:n.value});go('tasks')}),btn('Hapus',async()=>{await api('/api/tasks/delete',{id:x.id});go('tasks')},'bad')))}):el('div',{cls:'mut'},'Papan tugas kosong.'));
 $('#main').append(card('Tambah tugas',el('div',{cls:'row'},t,o),el('p'),de,el('p'),btn('Tambah',async()=>{await api('/api/tasks/add',{title:t.value,owner:o.value,detail:de.value});go('tasks')},'pri')),card('Papan tugas',list))},
async appr(){const d=await api('/api/approvals');const p=d.approvals.filter(a=>a.status==='pending'),h=d.approvals.filter(a=>a.status!=='pending');
 const item=a=>el('div',{},el('div',{},el('b',{},'#'+a.id+' '),a.tool,' ',el('span',{cls:'badge b-'+a.status},a.status),el('span',{cls:'mut small'},' · '+a.role+' · '+a.created)),el('pre',{},a.preview),
  a.status==='pending'?el('div',{cls:'row'},btn('✅ Setujui & jalankan',async()=>{await api('/api/approvals/decide',{id:a.id,ok:true});go('appr')},'ok'),btn('❌ Tolak',async()=>{await api('/api/approvals/decide',{id:a.id,ok:false});go('appr')},'bad')):a.result?el('pre',{cls:'mut small'},'Hasil: '+a.result.slice(0,500)):'');
 $('#main').append(card('Menunggu persetujuan ('+p.length+')',el('div',{cls:'list'},p.length?p.map(item):el('div',{cls:'mut'},'Tidak ada.'))),card('Riwayat',el('div',{cls:'list'},h.slice(0,30).map(item))))},
async jobs(){const d=await api('/api/jobs');const s=el('input',{placeholder:'daily 07:00 · every 30m · weekdays 09:00 · 0 9 * * 1'}),p=area('','90px'),aa=el('input',{type:'checkbox',style:'width:auto'}),as=el('input',{type:'checkbox',style:'width:auto'});p.placeholder='Instruksi lengkap, mis. "Cek apakah example.com online dan laporkan"';
 const list=el('div',{cls:'list'},d.jobs.length?d.jobs.map(j=>el('div',{},el('div',{},el('b',{},'#'+j.id+' '),j.kind==='company'?'🏢 Siklus perusahaan':j.prompt.slice(0,140)),
  el('div',{cls:'mut small'},`${j.schedule} · ${j.enabled?'aktif':'mati'} · berikut ${j.next_s} · terakhir ${j.last_s} · ${j.runs}× · ${(j.perms||(j.allow_actions?['write']:[])).join('+')||'baca-saja'}`),
  el('div',{cls:'row'},btn('▶️ Jalankan',()=>api('/api/jobs/run',{id:j.id})),btn(j.enabled?'Matikan':'Aktifkan',async()=>{await api('/api/jobs/toggle',{id:j.id});go('jobs')}),btn('Hapus',async()=>{if(confirm('Hapus tugas #'+j.id+'?')){await api('/api/jobs/delete',{id:j.id});go('jobs')}},'bad')))):el('div',{cls:'mut'},'Belum ada jadwal.'));
 $('#main').append(card('Buat tugas terjadwal',s,el('p'),p,el('p'),el('label',{},aa,' Boleh menulis file di workspace'),el('br'),el('label',{},as,' Boleh perintah shell (hanya bila sandbox aktif)'),el('p',{cls:'mut small'},'Default baca-saja. Aksi lain (posting, kirim, dll.) selalu masuk Persetujuan.'),btn('Simpan jadwal',async()=>{await api('/api/jobs/add',{schedule:s.value,prompt:p.value,allow_actions:aa.checked,allow_shell:as.checked});go('jobs')},'pri')),card('Jadwal',list))},
async skills(){const d=await api('/api/skills');for(const s of d.skills){const t=area(s.text,'240px');$('#main').append(card('🧩 '+s.name,el('p',{cls:'mut small'},s.desc+' · '+s.file),t,el('p'),
 el('div',{cls:'row'},btn('Simpan',()=>api('/api/skill',{name:s.name,text:t.value}).then(()=>toast('Tersimpan ✓')),'pri'),btn('Hapus',async()=>{if(confirm('Hapus skill '+s.name+'?')){await api('/api/skill/delete',{name:s.name});go('skills')}},'bad'))))}
 const n=el('input',{placeholder:'nama-skill'}),t=area('---\nname: nama-skill\ndescription: kapan skill ini dipakai\n---\n\n# Langkah\n1. ','200px');
 $('#main').append(card('Skill baru',n,el('p'),t,el('p'),btn('Buat',async()=>{await api('/api/skill',{name:n.value.trim(),text:t.value});go('skills')},'pri')))},
async model(){const box=el('div',{cls:'list'}),q=el('input',{placeholder:'cari model, mis. claude, gemini, deepseek'}),pv=el('select');let cur;
 async function load(){const d=await api('/api/models?q='+encodeURIComponent(q.value));cur=d;pv.innerHTML='';for(const p of d.providers){const o=el('option',{value:p},p);if(p===d.provider)o.selected=true;pv.append(o)}
  box.innerHTML='';if(d.error)box.append(el('div',{cls:'mut'},d.error));for(const m of d.models)box.append(el('div',{cls:'row'},el('span',{},(m===d.current?'▶ ':'')+m),btn('Pakai',async()=>{await api('/api/model',{model:m});toast('Model: '+m);load()})))}
 const manual=el('input',{placeholder:'atau ketik nama model persis'});
 $('#main').append(card('Model aktif',el('div',{cls:'row'},pv,btn('Ganti provider',async()=>{await api('/api/model',{provider:pv.value});load()})),el('p'),el('div',{cls:'row'},manual,btn('Pakai',async()=>{await api('/api/model',{model:manual.value});load()},'pri')),
  el('p',{cls:'mut small'},'Model per divisi diatur di tab Perusahaan (baris "model:").')),card('Daftar model',el('div',{cls:'row'},q,btn('Cari',load)),el('p'),box));q.addEventListener('keydown',e=>{if(e.key==='Enter')load()});await load()},
async rules(){for(const[w,title,hint]of[['rules','Aturan global (AGENTS.md)','Berlaku untuk semua percakapan & divisi.'],['memory','Memori jangka panjang','Fakta yang disimpan agent lewat tool remember.'],['mcp','Server MCP tambahan (mcp.json)','Format: {"servers": {"nama": {"url": "https://…/mcp", "headers": {…}}}}']]){
 const d=await api('/api/file?which='+w);const t=area(d.text,'200px');$('#main').append(card(title,el('p',{cls:'mut small'},hint),t,el('p'),btn('Simpan',()=>api('/api/file',{which:w,text:t.value}).then(()=>toast('Tersimpan ✓')),'pri')))}},
async config(){const d=await api('/api/env'),s=await api('/api/status');
 const ay=btn(s.grant?'Izin file 10 mnt: AKTIF (cabut)':'Izin file 10 mnt',async()=>{await api('/api/grant',{on:!s.grant});go('config')},s.grant?'bad':'');
 const cm=btn(s.company?'Mode perusahaan: AKTIF':'Mode perusahaan: MATI',async()=>{await api('/api/env',{key:'ARVE_COMPANY',value:s.company?'0':'1'});await api('/api/restart',{});toast('Restart… muat ulang halaman dalam ±15 detik')});
 $('#main').append(card('Pengaturan cepat',el('div',{cls:'row'},ay,cm,btn('🔄 Restart agent',async()=>{if(confirm('Restart sekarang?'))await api('/api/restart',{})},'pri'))));
 const list=el('div',{cls:'list'},d.env.map(v=>{const i=el('input',{type:v.secret?'password':'text',placeholder:v.set?(v.secret?v.value+' (tersimpan; isi untuk mengganti)':''):'kosong'});if(!v.secret)i.value=v.value;
  return el('div',{},el('div',{cls:'small'},el('b',{},v.key),' ',v.set?el('span',{cls:'badge b-done'},'terisi'):el('span',{cls:'badge'},'kosong')),el('div',{cls:'row'},i,btn('Simpan',async()=>{if(v.secret&&!i.value)return toast('Isi nilai baru dulu');await api('/api/env',{key:v.key,value:i.value});go('config')})))}));
 const nk=el('input',{placeholder:'NAMA_VARIABEL'}),nv=el('input',{placeholder:'nilai'});
 $('#main').append(card('Konfigurasi (.env)',el('p',{cls:'mut small'},d.file+' · perubahan berlaku setelah Restart. Nilai rahasia tidak pernah ditampilkan.'),list,el('h3',{},'Tambah variabel'),el('div',{cls:'row'},nk,nv,btn('Simpan',async()=>{await api('/api/env',{key:nk.value.trim(),value:nv.value});go('config')}))))},
async logs(){const d=await api('/api/logs');$('#main').append(card('Pemakaian token',el('pre',{},d.usage)),card('Aktivitas terbaru',el('pre',{},d.activity.join('\n')||'-')),card('Log perusahaan',el('pre',{},d.company||'-')),
 ...Object.entries(d.jobs).map(([k,v])=>card('Log '+k,el('pre',{},v))))}
};
api('/api/status').then(s=>{CO=s.company;show(true)}).catch(()=>show(false));
</script></body></html>"""
