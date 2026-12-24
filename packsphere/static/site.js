"use strict";const $=id=>document.getElementById(id);let token=sessionStorage.getItem('ps_token')||'',tenants=[],locale='en';const msg=t=>$('message').textContent=t;async function api(path,opts={}){const h={...(opts.headers||{})};if(token)h.Authorization='Bearer '+token;if(opts.json){h['Content-Type']='application/json';opts.body=JSON.stringify(opts.json);delete opts.json;}const r=await fetch(path,{...opts,headers:h});if(!r.ok){let d=await r.json().catch(()=>({}));throw Error(d.detail||r.statusText)}return r.json()}function row(a,b){const el=document.createElement('div');el.className='item';const left=document.createElement('span');left.textContent=a;const right=document.createElement('small');right.textContent=b;el.append(left,right);return el}function size(n){return (n/1048576).toFixed(2)+' MiB'}async function refresh(){const slug=$('tenant').value;if(!slug)return;const [usage,files,events]=await Promise.all([api(`/api/tenants/${encodeURIComponent(slug)}/usage`),api(`/api/tenants/${encodeURIComponent(slug)}/artifacts`),api(`/api/tenants/${encodeURIComponent(slug)}/events`)]);$('used').textContent=size(usage.storage_bytes);$('quota').textContent=size(usage.quota_bytes);$('uploaded').textContent=size(usage.upload_bytes);$('artifacts').replaceChildren();for(const f of files){const el=document.createElement('div');el.className='item';const a=document.createElement('a');a.textContent=f.name;a.href=`/files/${encodeURIComponent(slug)}/${encodeURIComponent(f.name)}`;if(f.visibility==='private'){a.onclick=async e=>{e.preventDefault();try{const r=await fetch(a.href,{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error('Download failed');const blob=await r.blob();const u=URL.createObjectURL(blob);const link=document.createElement('a');link.href=u;link.download=f.name;link.click();URL.revokeObjectURL(u)}catch(x){msg(x.message)}}}el.append(a,document.createTextNode(`${size(f.size)} · ${f.visibility}`));$('artifacts').append(el)}$('events').replaceChildren(...events.map(e=>row(e.kind+' · '+size(e.bytes),e.reference)))}async function load(){if(!token)return;try{const [me,ts]=await Promise.all([api('/api/me'),api('/api/tenants')]);$('loginPanel').hidden=true;$('workspace').hidden=false;$('logout').hidden=false;$('hello').textContent='Welcome, '+me.username;tenants=ts;const old=$('tenant').value;$('tenant').replaceChildren(...ts.map(t=>{const o=document.createElement('option');o.value=t.slug;o.textContent=t.slug;return o}));if(ts.some(t=>t.slug===old))$('tenant').value=old;else if(ts.length)$('tenant').value=ts[0].slug;if(me.is_admin){$('adminPanel').hidden=false;await refreshBackups();await refreshAudit();await Promise.all([refreshMirrors(),refreshMirrorJobs()]);const u=await api('/api/users');$('users').replaceChildren(...u.map(x=>row(x.username,x.is_admin?'Admin':'User')))}await refresh()}catch(e){token='';sessionStorage.removeItem('ps_token');msg(e.message)}}$('loginForm').onsubmit=async e=>{e.preventDefault();try{const f=new FormData(e.target);const r=await api('/api/login',{method:'POST',json:{username:f.get('username'),password:f.get('password')}});token=r.access_token;sessionStorage.setItem('ps_token',token);msg('');await load()}catch(x){msg(x.message)}};$('logout').onclick=()=>{sessionStorage.removeItem('ps_token');location.reload()};$('tenant').onchange=()=>refresh().catch(x=>msg(x.message));$('uploadForm').onsubmit=async e=>{e.preventDefault();try{const f=$('file').files[0],data=new FormData();data.append('file',f);await api(`/api/tenants/${encodeURIComponent($('tenant').value)}/artifacts/${encodeURIComponent(f.name)}?visibility=${$('visibility').value}`,{method:'POST',body:data});msg('Upload complete');await refresh()}catch(x){msg(x.message)}};$('newTenant').onsubmit=async e=>{e.preventDefault();try{await api('/api/tenants',{method:'POST',json:{slug:new FormData(e.target).get('slug')}});e.target.reset();await load()}catch(x){msg(x.message)}};$('newUser').onsubmit=async e=>{e.preventDefault();try{const f=new FormData(e.target);await api('/api/users',{method:'POST',json:{username:f.get('username'),password:f.get('password')}});e.target.reset();msg('User created');await load()}catch(x){msg(x.message)}};$('language').onclick=()=>{locale=locale==='en'?'it':'en';document.querySelectorAll('[data-en]').forEach(el=>el.textContent=el.dataset[locale]);document.documentElement.lang=locale};load();
async function refreshBackups(){if(!$('backupList'))return;try{const [rows,cfg]=await Promise.all([api('/api/admin/backups'),api('/api/admin/backups/settings')]);$('backupConfig').textContent=`${cfg.backend} · ${cfg.path} · Retention ${cfg.retention_days} days`;const el=$('backupList');el.replaceChildren();for(const b of rows){const item=document.createElement('div');item.className='item';const description=document.createElement('span');description.textContent=`${b.filename} · ${size(b.size)}`;const download=document.createElement('button');download.type='button';download.textContent='Download';download.onclick=async()=>{try{const r=await fetch(`/api/admin/backups/${b.id}/download`,{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error('Download failed');const u=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=u;a.download=b.filename;a.click();setTimeout(()=>URL.revokeObjectURL(u),10000)}catch(e){msg(e.message)}};const del=document.createElement('button');del.type='button';del.textContent='Delete';del.onclick=async()=>{if(!confirm(`Delete ${b.filename}?`))return;try{await api(`/api/admin/backups/${b.id}`,{method:'DELETE'});await refreshBackups()}catch(e){msg(e.message)}};item.append(description,download,del);el.append(item)}}catch(e){msg(e.message)}}
$('backupNow').onclick=async()=>{try{await api('/api/admin/backups',{method:'POST'});await refreshBackups();msg('Backup created')}catch(e){msg(e.message)}};
$('backupCleanup').onclick=async()=>{try{const preview=await api('/api/admin/backups/cleanup?dry_run=true',{method:'POST'});if(!preview.backup_ids.length){msg('No expired backups');return}if(!confirm(`Delete ${preview.backup_ids.length} expired backups?`))return;await api('/api/admin/backups/cleanup?dry_run=false',{method:'POST'});await refreshBackups()}catch(e){msg(e.message)}};

// The footer reflects server release metadata rather than a stale compiled value.
fetch('/healthz').then(r=>r.ok?r.json():Promise.reject(Error('health check failed'))).then(info=>{
  const el=document.getElementById('ver');
  if(el)el.textContent=info.version+'-r'+info.revision;
}).catch(()=>{const el=document.getElementById('ver');if(el)el.textContent='unknown';});

let auditPage=1,auditPages=1;
async function refreshAudit(){
  if(!$('auditResults'))return;
  const form=new FormData($('auditFilters'));const query=new URLSearchParams({page:String(auditPage)});
  for(const k of ['q','outcome'])if(form.get(k))query.set(k,form.get(k));
  const [data,settings]=await Promise.all([api('/api/admin/audit?'+query),api('/api/admin/audit/settings')]);
  auditPages=data.pages;$('auditPage').textContent=`${data.page} / ${Math.max(1,data.pages)} · ${data.total}`;
  $('auditResults').replaceChildren(...data.records.map(e=>row(`${e.occurred_at} · ${e.action} · ${e.resource}`,`${e.status_code} · ${e.outcome} · user ${e.actor_id||'?'}`)));
  $('auditSettings').elements.retention_days.value=settings.retention_days;
  $('auditSettings').elements.page_size.value=settings.page_size;
  $('auditPrev').disabled=auditPage<=1;$('auditNext').disabled=auditPage>=auditPages;
}
$('auditFilters').onsubmit=async e=>{e.preventDefault();auditPage=1;try{await refreshAudit()}catch(x){msg(x.message)}};
$('auditPrev').onclick=async()=>{auditPage=Math.max(1,auditPage-1);try{await refreshAudit()}catch(e){msg(e.message)}};
$('auditNext').onclick=async()=>{auditPage=Math.min(auditPages,auditPage+1);try{await refreshAudit()}catch(e){msg(e.message)}};
$('auditSettings').onsubmit=async e=>{e.preventDefault();const f=new FormData(e.target);try{await api('/api/admin/audit/settings',{method:'PATCH',json:{retention_days:Number(f.get('retention_days')),page_size:Number(f.get('page_size'))}});auditPage=1;await refreshAudit()}catch(x){msg(x.message)}};
$('auditPurge').onclick=async()=>{try{
  const mode=$('auditPurgeMode').value,p=new URLSearchParams({dry_run:'true'});
  if(mode==='before_date'){
    const v=$('auditPurgeDate').value;if(!v)throw Error('Select a UTC date / Seleziona una data UTC');
    p.set('before',v+':00Z');
  } else if(mode==='keep_latest'){
    const v=$('auditPurgeCount').value;
    if(!/^\d+$/.test(v))throw Error('Enter a valid record count / Inserisci un numero valido');
    p.set('keep_latest',v);
  }
  const preview=await api('/api/admin/audit/purge?'+p,{method:'POST'});
  if(!preview.eligible){msg('No records eligible / Nessun record da eliminare');return;}
  const detail=mode==='before_date'?'before '+p.get('before'):mode==='keep_latest'?'keeping latest '+p.get('keep_latest'):'outside retention';
  if(!confirm(`Permanently delete ${preview.eligible} audit records (${detail})? / Eliminare definitivamente ${preview.eligible} record?`))return;
  p.set('dry_run','false');let removed=0;
  for(let round=0;round<200;round++){
    const result=await api('/api/admin/audit/purge?'+p,{method:'POST'});
    removed+=result.deleted;if(!result.remaining_eligible||!result.deleted)break;
  }
  msg(`Deleted / Eliminati: ${removed}`);await refreshAudit();
}catch(e){msg(e.message)}};
$('auditExport').onclick=async()=>{try{const f=new FormData($('auditFilters'));const q=new URLSearchParams();for(const k of ['q','outcome'])if(f.get(k))q.set(k,f.get(k));const r=await fetch('/api/admin/audit/export?'+q,{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error('Export denied');const u=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=u;a.download='packsphere-audit.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),10000)}catch(e){msg(e.message)}};

async function refreshMirrors(){const data=await api('/api/admin/mirrors');const list=$('mirrorList');list.replaceChildren();for(const m of data){const el=document.createElement('div');el.className='item';const info=document.createElement('span');info.textContent=m.configuration.name+' · '+m.configuration.protocol+' · '+(m.status.status||'ready');const preview=document.createElement('button');preview.type='button';preview.textContent='Preview';preview.onclick=()=>runMirror(m.configuration.name,true);const run=document.createElement('button');run.type='button';run.textContent='Run';run.onclick=()=>{if(confirm('Run mirror '+m.configuration.name+'?'))runMirror(m.configuration.name,false)};el.append(info,preview,run);list.append(el)}}
async function runMirror(name,dry){try{const result=await api('/api/admin/mirrors/'+encodeURIComponent(name)+'/run?dry_run='+dry,{method:'POST'});$('mirrorResult').textContent='Queued job #'+result.job_id;await refreshMirrors();await refreshMirrorJobs()}catch(e){$('mirrorResult').textContent=e.message}}
$('mirrorRefresh').onclick=()=>Promise.all([refreshMirrors(),refreshMirrorJobs()]).catch(e=>msg(e.message));
$('mirrorSave').onclick=async()=>{try{const config=JSON.parse($('mirrorConfig').value);await api('/api/admin/mirrors',{method:'PUT',json:config});$('mirrorResult').textContent='Saved';await refreshMirrors()}catch(e){$('mirrorResult').textContent=e.message}};

async function downloadMirrorReport(jobId, button) {
  const result = $('mirrorResult');
  const label = (en, it) => locale === 'it' ? it : en;
  const failed = label('Report download failed', 'Download del report non riuscito');
  const invalid = label('Invalid mirror report', 'Report del mirror non valido');
  button.disabled = true;
  result.textContent = label('Downloading report…', 'Download del report in corso…');
  try {
    if (!token || !Number.isSafeInteger(jobId) || jobId < 1) throw Error(failed);
    const response = await fetch(`/api/admin/mirrors/jobs/${jobId}/download`, {
      headers: {Authorization: 'Bearer ' + token},
      mode: 'same-origin',
      cache: 'no-store',
      redirect: 'error'
    });
    if (response.status === 404) throw Error(label('Report unavailable', 'Report non disponibile'));
    if (!response.ok) throw Error(`${failed} (HTTP ${response.status})`);
    const type = response.headers.get('Content-Type') || '';
    if (type.split(';')[0].trim().toLowerCase() !== 'application/json') throw Error(invalid);
    const blob = await response.blob();
    const report = JSON.parse(await blob.text());
    if (report?.job_id !== jobId || !report.progress || typeof report.progress !== 'object'
        || Array.isArray(report.progress)) throw Error(invalid);
    const link = document.createElement('a');
    const url = URL.createObjectURL(blob);
    try {
      link.href = url;
      link.download = `mirror-job-${jobId}.json`;
      document.body.appendChild(link);
      link.click();
      result.textContent = label('Download started', 'Download avviato') + ' · ' + link.download;
    } finally {
      link.remove();
      // Let the browser consume the object URL before releasing it.
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    }
  } catch (error) {
    result.textContent = error instanceof SyntaxError ? invalid : error instanceof TypeError ? failed : error.message;
  } finally {
    button.disabled = false;
  }
}

async function refreshMirrorJobs() {
  const panel = $('mirrorJobs');
  if (!panel) return;
  try {
    const data = await api('/api/admin/mirrors/jobs');
    panel.replaceChildren();
    for (const job of data.jobs) {
      const item = document.createElement('div');
      item.className = 'item';
      const label = document.createElement('span');
      label.textContent = `#${job.id} · ${job.mirror} · ${job.status} · attempts ${job.attempts}`
        + (job.last_error ? ' · ' + job.last_error : '');
      item.append(label);
      function action(en, it, handler) {
        const button = document.createElement('button');
        button.type = 'button';
        button.dataset.en = en;
        button.dataset.it = it;
        button.textContent = button.dataset[locale];
        button.onclick = async () => {
          try { await handler(button); }
          catch (error) { $('mirrorResult').textContent = error.message; }
        };
        item.append(button);
      }
      action('Progress', 'Avanzamento', async () => {
        const report = await api(`/api/admin/mirrors/jobs/${job.id}/report`);
        $('mirrorResult').textContent = JSON.stringify(report);
      });
      action('Download report', 'Scarica report', button => downloadMirrorReport(job.id, button));
      if (job.status === 'failed') {
        action('Retry', 'Riprova', async () => {
          await api(`/api/admin/mirrors/jobs/${job.id}/retry`, {method: 'POST'});
          await refreshMirrorJobs();
        });
      }
      panel.append(item);
    }
  } catch (error) {
    panel.textContent = error.message;
  }
}
