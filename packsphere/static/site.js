/* PackSphere console. Server values enter text nodes or escaped attributes.
 * Session credentials stay within this tab. Generated secrets are shown only in a dialog. */
const $ = id => document.getElementById(id);
const enc = encodeURIComponent;
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
})[c]);
const query = values => new URLSearchParams(Object.entries(values).filter(([,v]) => v !== '' && v != null));
const pathOf = (...parts) => parts.map(enc).join('/');
let locale = localStorage.getItem('ps_locale') === 'it' ? 'it' : 'en';
let token = sessionStorage.getItem('ps_token') || '';
let me, tenants = [], slug, role, info, current, generation = 0, timer, controller;
const t = (en,it) => locale === 'it' ? it : en;
const owner = () => me.is_admin || role === 'owner';
const write = () => owner() || ['publisher','maintainer'].includes(role);
const tenant = path => '/api/tenants/' + enc(slug) + path;
const num = n => Number(n).toLocaleString(locale);
const money = n => Number(n).toLocaleString(locale,{style:'currency',currency:'EUR'});
function bytes(n) {
  if (n == null) return t('Unlimited','Illimitata');
  const unit=Math.max(0,Math.min(4,Math.floor(Math.log(n || 1)/Math.log(1024))));
  return (n/1024**unit).toLocaleString(locale,{maximumFractionDigits:2})+' '+['B','KiB','MiB','GiB','TiB'][unit];
}
function when(s) {
  if (!s) return '—';
  const date=new Date(/[Zz]|[+-]\d\d:\d\d$/.test(s)?s:s+'Z');
  return isNaN(date)?'—':date.toLocaleString(locale,{dateStyle:'medium',timeStyle:'short'});
}
const states = {
  acknowledged:['Acknowledged','Preso in carico'],
  'direct.publish':['Direct publication','Pubblicazione diretta'], 'direct.rollback':['Direct rollback','Ripristino diretto'],
  'direct.backup':['Direct backup','Backup diretto'], 'direct.verify':['Backup verification','Verifica backup'],
  'Worker lease expired':['Lease expired','Prenotazione scaduta'],
  'Maximum attempts reached before claim':['Attempt limit reached','Limite tentativi raggiunto'],
  'Direct operation failed or lease lost':['Failure or lost lease','Errore o prenotazione persa'],
  owner:['Owner','Proprietario'], maintainer:['Maintainer','Gestore'], publisher:['Publisher','Editore'],
  reader:['Reader','Lettore'], admin:['Administrator','Amministratore'], user:['User','Utente'],
  active:['Active','Attivo'], disabled:['Disabled','Disabilitato'], deleted:['Deleted','Eliminato'],
  expired:['Expired','Scaduta'], revoked:['Revoked','Revocata'], ready:['Ready','Pronto'],
  reserved:['Reserved','Prenotato'], committed:['Committed','Confermato'], success:['Success','Riuscito'],
  queued:['Queued','In coda'], running:['Running','In corso'], failed:['Failed','Fallito'],
  denied:['Denied','Negato'], failure:['Failure','Errore'], error:['Error','Errore'], completed:['Completed','Completato'],
  cancelled:['Cancelled','Annullato'], uncertain:['Unconfirmed','Da verificare'], pending:['Pending','In attesa'],
  private:['Private','Privato'], public:['Public','Pubblico'], read:['Read','Lettura'],
  upload:['Upload','Caricamento'], publish:['Publish','Pubblicazione'], draft:['Draft','Bozza'],
  reviewed:['Reviewed','Revisionata'], void:['Voided','Annullata'], upload_bytes:['Uploaded bytes','Byte caricati'],
  download_bytes:['Downloaded bytes','Byte scaricati'], storage_byte_hours:['Byte-hours','Byte-ora'],
  publish_jobs:['Publications','Pubblicazioni'], backup:['Backup','Backup'], oci_replica:['OCI replica','Replica OCI'],
  failed_jobs:['Failed jobs','Attività fallite'], expired_jobs:['Expired jobs','Attività scadute'],
  dead_letter:['Undelivered messages','Messaggi non recapitati'], low_space:['Low disk space','Spazio su disco insufficiente'],
  failed_backups:['Failed backups','Backup falliti'], audit_incomplete:['Unconfirmed audit operations','Operazioni audit non confermate'],
  past_due:['Past due','Insoluto'], refunded:['Refunded','Rimborsato'], accepted:['Accepted','Accettata'],
  rejected:['Rejected','Rifiutata'], reconciled:['Reconciled','Riconciliata'], mismatch:['Mismatch','Discrepanza'],
  'never-run':['Never run','Mai eseguito'], publish_apt:['APT publication','Pubblicazione APT'], publish_rpm:['RPM publication','Pubblicazione RPM'],
  verify:['Verification','Verifica'], local:['Local','Locale'],
  mirror:['Mirror','Mirror'], ok:['OK','OK'], unavailable:['Unavailable','Non disponibile']
};
const word = key => Object.hasOwn(states,key)? t(...states[key]) : String(key ?? '—');
const badge = key => `<span class="badge ${['mismatch','past_due','rejected','failed','error','expired','failure','unavailable','revoked','denied','deleted'].includes(key)?'bad':['running','pending','disabled','queued','uncertain','cancelled'].includes(key)?'wait':''}">${esc(word(key))}</span>`;
const iconPaths = {
  overview:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  files:'M3 6V4h7l2 3h9v13H3z M3 10h18',
  repositories:'M4 5h16v6H4z M4 14h16v6H4z M7 8h1 M7 17h1',
  oci:'M12 2 3 7v10l9 5 9-5V7z M3 7l9 5 9-5 M12 12v10',
  access:'M3 20v-1a6 6 0 0 1 12 0v1 M5 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0 M17 4a4 4 0 0 1 0 7 M17 14q5 1 5 6',
  credentials:'M14 13a6 6 0 1 0-3-3L3 18v3h4v-3h3z M17 7h.1',
  billing:'M5 3h14v18l-3-2-4 2-4-2-3 2z M9 8h6 M9 12h6',
  users:'M3 21v-2a6 6 0 0 1 12 0v2 M5 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0 M19 7v6 M16 10h6',
  operations:'M2 12h5l3-9 4 18 3-9h5', mirrors:'M4 7h16l-4-4 M20 17H4l4 4',
  backups:'M5 6a9 9 0 1 1-2 10 M3 3v5h5 M12 7v5l3 2',
  audit:'M4 4h16v16H4z M8 8h8 M8 12h8 M8 16h4',
  account:'M12 3a4 4 0 1 0 .01 0 M4 21a8 7 0 0 1 16 0',
  menu:'M3 5h18 M3 12h18 M3 19h18', refresh:'M20 5v6h-6 M4 19v-6h6 M4 9a8 8 0 0 1 15-1l1 3 M20 15a8 8 0 0 1-15 1l-1-3'
};
const icon = key => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${iconPaths[key]}"/></svg>`;
const brand = '<div class="brand"><img src="/static/cube.svg" alt="">PackSphere</div>';
const actions = new Map();
let actionId=0;
function bind(handler) {
  const id=String(++actionId);
  actions.set(id,handler);
  return `data-action="${id}"`;
}
const btn = (label,fn,kind='',id='') => `<button type="button" class="${kind}" ${id?'id="'+id+'"':''} ${bind(fn)}>${label}</button>`;
const submit = (label,kind='primary') => `<button class="${kind}" type="submit">${label}</button>`;
const form = (id,body,fn) => `<form id="${id}" ${bind(fn)}>${body}</form>`;
const row = (...items) => `<div class="row">${items.join('')}</div>`;
const fields = (...items) => `<div class="formgrid">${items.join('')}</div>`;
const grid = (...items) => `<div class="grid">${items.join('')}</div>`;
const panel = (title,body) => `<section class="panel"><h2>${title}</h2>${body}</section>`;
const hint = text => `<p class="hint">${text}</p>`;
const empty = text => `<div class="empty">${text || t('No records yet','Nessun dato presente')}</div>`;
const input = (name,label,type='text',value='',attrs='required') =>
  `<label>${label}<input name="${name}" type="${type}" value="${esc(value)}" ${attrs}></label>`;
const option = (value,label,selected) => `<option value="${esc(value)}" ${value===selected?'selected':''}>${esc(label)}</option>`;
const select = (name,label,values,selected) => `<label>${label}<select name="${name}">${values.map(v=>Array.isArray(v)?option(v[0],v[1],selected):option(v,word(v),selected)).join('')}</select></label>`;
const table = (labels,rows,emptyText) => !rows.length ? empty(emptyText) :
  `<div class="table" tabindex="0"><table><thead><tr>${labels.map(l=>'<th scope="col">'+l+'</th>').join('')}</tr></thead><tbody>${rows.map(cells=>'<tr>'+cells.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
const stats = (...items) => `<div class="stats">${items.map(([key,value,extra=''])=>`<div class="metric"><small>${key}</small><strong>${value}</strong>${extra}</div>`).join('')}</div>`;
const buttons = (...items) => '<div class="actions">'+items.join('')+'</div>';
const details = (summary,body) => `<details><summary>${summary}</summary>${body}</details>`;
const raw = value => `<pre>${esc(JSON.stringify(value,null,2))}</pre>`;
const randomKey = () => Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
const msg = (text,error=false) => {
  const node=$('message');
  clearTimeout(timer);
  node.className=error?'error':'';
  node.textContent=text;
  node.hidden=!text;
  if (text) timer=setTimeout(()=>node.hidden=true,error?10000:4800);
};
$('message').onclick=()=>msg('');
function dialog(title,body) {
  const box=$('dialog');
  box.innerHTML=`<section class="stack"><div class="row between"><h2 id="modalHeading">${title}</h2>${btn(t('Close','Chiudi'),()=>box.close())}</div>${body}<p role="alert" id="modalError"></p></section>`;
  if (!box.open) box.showModal();
}
$('dialog').onclose=()=>{if(!$('dialog').open) $('dialog').replaceChildren();};
function fail(error) {
  if (error.name==='AbortError') return;
  const text=error instanceof SyntaxError ? t('Invalid JSON','JSON non valido') :
    error instanceof TypeError ? t('Connection or response error. Refresh and retry.','Errore di rete o di risposta. Aggiorna e riprova.') : error.message;
  if ($('dialog').open) $('modalError').textContent=text;
  else msg(text,true);
}
function httpError(status,detail) {
  const messages={
    400:t('Invalid request','Richiesta non valida'),401:t('Invalid credentials or expired session','Credenziali non valide o sessione scaduta'),
    403:t('Permission denied','Permesso negato'),404:t('Resource not found','Risorsa non trovata'),
    409:t('Conflict. Check the current state and retry.','Conflitto. Controlla lo stato e riprova.'),
    412:t('The file has changed. Refresh first.','Il file è cambiato. Aggiorna prima di procedere.'),
    413:t('Upload limit or quota exceeded','Limite di caricamento o quota superati'),
    422:t('Check the supplied values and permissions','Controlla i valori inseriti e le autorizzazioni'),
    429:t('Too many requests. Wait before retrying.','Troppe richieste. Attendi prima di riprovare.'),
    503:t('Service or dependency unavailable','Servizio o dipendenza non disponibile')
  };
  const hints={
    'Assign another active owner first':t('Assign another active owner first','Assegna prima un altro proprietario attivo'),
    'Referenced blob or grace period active':t('Blob in use or grace period active','Blob in uso o periodo di tolleranza attivo'),
    'Backup integrity verification failed':t('Backup verification failed. Check the source copy.','Verifica del backup non riuscita. Controlla la copia originale.'),
    'Backup unavailable':t('Backup unavailable','Backup non disponibile'),
    'Empty file':t('Choose a non-empty file','Scegli un file non vuoto'),
    'Invalid artifact name':t('Invalid file name','Nome file non valido'),
    'Invalid tenant/project filter':t('Invalid workspace or project filter','Filtro spazio o progetto non valido'),
    'Review sandbox discrepancies first':t('Review the simulation discrepancies first','Verifica prima le discrepanze della simulazione'),
    'Username exists':t('Username already in use','Nome utente già in uso'),
    'Tenant exists':t('Workspace already exists','Spazio già esistente'),
    'Already a member':t('Already a member','Utente già presente'),
    'User not found':t('User not found','Utente non trovato'),
    'Artifact already exists':t('File already exists. Use Replace.','File già presente. Usa Sostituisci.'),
    'Incorrect password':t('Incorrect password','Password errata'),
    'Only public artifacts may be published':t('Select only public files','Scegli solo file pubblici')
  };
  const message=(typeof detail==='string' && Object.hasOwn(hints,detail) && hints[detail]) ||
    messages[status] || t('Request failed','Richiesta non riuscita');
  return new Error(message+' (HTTP '+status+')');
}
async function request(path,method='GET',json,headers={}) {
  const auth=token ? {Authorization:'Bearer '+token} : {};
  const opts={method,mode:'same-origin',cache:'no-store',redirect:'error',headers:{...auth,...headers}};
  if (method==='GET') opts.signal=controller?.signal;
  if(json !== undefined) {
    opts.headers['Content-Type']='application/json';
    opts.body=JSON.stringify(json);
  }
  const response=await fetch(path,opts);
  if (!response.ok) {
    const data=await response.json().catch(()=>({}));
    if (response.status===401 && token && path!=='/api/login') logout();
    throw httpError(response.status,data.detail);
  }
  return response;
}
async function api(...args) {
  const text=await (await request(...args)).text();
  return text?JSON.parse(text):null;
}
function saveBlob(blob,filename) {
  const url=URL.createObjectURL(blob), link=document.createElement('a');
  try{
    link.href=url;
    link.download=filename;
    document.body.appendChild(link);
    link.click();
  }finally{
    link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),10000);
  }
}
async function download(path,filename) {
  const response=await request(path);
  saveBlob(await response.blob(),filename);
}
function getButton(path,filename,label=t('Download','Scarica')) {
  return btn(label,()=>download(path,filename));
}
async function changed(text=t('Changes saved','Modifiche salvate')) {
  if ($('dialog').open) $('dialog').close();
  await render();
  msg(text);
}
async function mutate(path,method,json,confirmText,headers) {
  if(confirmText && !confirm(confirmText)) return;
  await api(path,method,json,headers);
  await changed();
}
function logout() {
  jobStatus=''; jobBefore=null;
  token='';
  sessionStorage.removeItem('ps_token');
  me=null;
  tenants=[];
  slug='';
  history.replaceState(null,'',location.pathname);
  render();
}
let busy=false, pendingNavigation=null;
async function execute(node) {
  const handler=actions.get(node.dataset.action);
  if (!handler || busy) return;
  busy=true;
  const button=node.tagName==='FORM'?node.querySelector('button[type=submit]'):node;
  if(button)button.disabled=true;
  if($('modalError'))$('modalError').textContent='';
  msg('');
  $('activity').hidden=false;
  try {
    if (node.tagName==='FORM') await handler(Object.fromEntries(new FormData(node)),node);
    else await handler(node);
  } catch(e) { fail(e); }
  finally{
    if(button)button.disabled=false;
    busy=false;
    if($('activity'))$('activity').hidden=true;
    // Keep the latest click while a write or language switch redraws the workspace.
    const next=pendingNavigation;
    pendingNavigation=null;
    if(next && me && !$('dialog').open) location.hash=next;
  }
}
document.addEventListener('submit',e=>{e.preventDefault(); execute(e.target);});
document.addEventListener('click',e=>{
  const button=e.target.closest('button[data-action]');
  if(button)execute(button);
  const link=e.target.closest('nav a');
  if(busy && link && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey) {
    e.preventDefault();
    pendingNavigation=link.hash;
  }
  const nav=$('nav');
  if(nav && !nav.contains(e.target) && !e.target.closest('#menu')) nav.classList.remove('open');
});
document.addEventListener('keydown',e=>{if(e.key==='Escape')$('nav')?.classList.remove('open');});
const routes={
  overview:['Overview','Panoramica',overview], files:['Files','File',files],
  repositories:['Repositories','Repository',repositories], oci:['OCI registry','Registro OCI',oci],
  access:['Members & quotas','Membri e quote',access], credentials:['Credentials','Credenziali',credentials],
  billing:['Accounting','Contabilità',billing], account:['My account','Il mio profilo',account],
  users:['Users & limits','Utenti e limiti',users,true], operations:['Health & jobs','Stato e attività',operations,true],
  mirrors:['Mirrors','Mirror',mirrors,true], backups:['Backup & recovery','Backup e ripristino',backups,true],
  audit:['Audit log','Registro audit',audit,true]
};
function language() {
  return btn(t('Italiano','English'), async()=>{
    locale=t('it','en');
    localStorage.setItem('ps_locale',locale);
    await render();
  },'','language');
}
function loginPanel() {
  return `<div class="welcome"><section class="login">
    <div class="art">${brand}
      <svg viewBox="0 0 300 225" aria-hidden="true">
        <defs>
          <pattern id="grid" width="50" height="28" patternUnits="userSpaceOnUse"><path d="M0 14 25 0 50 14 25 28Z" fill="none" stroke="#8ac4c8" stroke-opacity=".24"/></pattern>
          <g id="box" stroke="#89efdc" stroke-width="1.5" stroke-linejoin="round">
            <path d="m0 0 45-25 45 25-45 25Z" fill="#287c79"/><path d="m0 0 45 25v50L0 50Z" fill="#155562"/>
            <path d="m45 25 45-25v50L45 75Z" fill="#173844"/><path d="m23-13 45 25v17" fill="none"/>
          </g>
        </defs>
        <rect width="300" height="225" fill="url(#grid)"/>
        <use href="#box" x="48" y="106"/><use href="#box" x="162" y="106"/>
        <use href="#box" x="105" y="49"/><use href="#box" x="105" y="138"/>
      </svg>
      <p>${t('Software repositories and artifact storage','Repository software e archiviazione degli artefatti')}</p>
    </div>
    <div class="entry stack"><div class="row between"><h1>${t('Sign in','Accedi')}</h1>${language()}</div>
    ${form('loginForm',input('username',t('Username','Nome utente'),'text','','required autocomplete="username"')+
      input('password','Password','password','','required autocomplete="current-password"')+
      submit(t('Sign in','Accedi')),async data=>{
        const result=await api('/api/login','POST',data);
        token=result.access_token;
        sessionStorage.setItem('ps_token',token);
        await initialize();
      })}
    <small>PackSphere · EUPL-1.2</small></div></section></div>`;
}
async function readTenants(preferred) {
  tenants=await api('/api/tenants');
  slug=tenants.find(o=>o.slug===preferred)?.slug || tenants[0]?.slug || '';
  sessionStorage.setItem('ps_workspace',slug);
}
async function initialize() {
  if (!token) return render();
  try{
    [me,info]=await Promise.all([api('/api/me'),api('/api/info')]);
    await readTenants(sessionStorage.getItem('ps_workspace'));
    await render();
  }catch(e){logout();fail(e);}
}
function navigation() {
  const links=Object.entries(routes).filter(([,v])=>!v[3] || me.is_admin).map(([id,view])=>{
    const group=id==='overview'?t('Workspace','Spazio di lavoro'):id==='users'?t('Administration','Amministrazione'):'';
    return (group?`<div class="group">${group}</div>`:'')+
      `<a href="#${id}" ${current===id?'aria-current="page"':''}>${icon(id)}${t(...view)}</a>`;
  }).join('');
  return `<aside class="nav" id="nav">${brand}
    <label>${t('Workspace','Spazio di lavoro')}<select id="tenant">${tenants.map(o=>option(o.slug,o.slug,slug)).join('')}</select></label>
    ${btn(t('+ New workspace','+ Nuovo spazio'),newTenant,'','addTenant')}
    <nav>${links}</nav><footer>v${esc(info.version)}-r${esc(info.revision)} · EUPL-1.2</footer></aside>`;
}
function newTenant() {
  dialog(t('New workspace','Nuovo spazio'),form('newTenant',
    input('slug',t('Name · lowercase letters, digits and hyphens','Nome · minuscole, numeri e trattini'),'text','','required pattern="[a-z0-9][a-z0-9\\-]{1,62}"')+
    input('quota_bytes',t('Quota in bytes · optional','Quota in byte · opzionale'),'number','','min="1"')+
    submit(t('Create workspace','Crea spazio')),async data=>{
      await api('/api/tenants','POST',{slug:data.slug,quota_bytes:data.quota_bytes?Number(data.quota_bytes):null});
      await readTenants(data.slug);
      await changed();
    }));
}
function screenHeader() {
  return `<header>${btn(icon('menu')+'<span>Menu</span>',()=>$('nav').classList.toggle('open'),'','menu')}
    <div class="identity"><span class="avatar">${esc(me.username.slice(0,1).toUpperCase())}</span><b>${esc(me.username)}</b></div>
    ${language()}${btn(t('Sign out','Esci'),logout,'','logout')}</header>`;
}
async function render() {
  const id=++generation;
  controller?.abort();
  controller=new AbortController();
  actions.clear();
  $('dialog').close();
  const bar='<progress id="activity" aria-label="'+t('Loading','Caricamento')+'" hidden></progress>';
  document.documentElement.lang=locale;
  if (!me) {
    $('shell').innerHTML=bar+loginPanel();
    document.title=t('Sign in','Accedi')+' · PackSphere';
    return;
  }
  current=location.hash.slice(1);
  if(!Object.hasOwn(routes,current) || (routes[current][3]&&!me.is_admin))current='overview';
  const view=routes[current], name=t(...view);
  document.title=name+' · PackSphere';
  $('shell').innerHTML=bar+navigation()+'<div>'+screenHeader()+
    `<main><div class="title"><div><div class="eyebrow">${view[3]?t('Administration','Amministrazione'):current==='account'?'PackSphere':esc(slug)}</div>
      <h1>${name}</h1></div>${btn(icon('refresh')+t('Refresh','Aggiorna'),render,'','reload')}</div>
      <div id="view" class="stack" aria-live="polite">${t('Loading…','Caricamento…')}</div></main></div>`;
  $('tenant').onchange=()=>{
    if(busy){$('tenant').value=slug;return;}
    slug=$('tenant').value;
    sessionStorage.setItem('ps_workspace',slug);
    render();
  };
  $('activity').hidden=false;
  try {
    if (!view[3] && current!=='account') {
      if(!slug) {
        $('view').innerHTML=panel(t('No workspace','Nessuno spazio'),btn(t('Create workspace','Crea spazio'),newTenant,'primary'));
        return;
      }
      const members=await api(tenant('/members'));
      if (id!==generation) return;
      role=me.is_admin?'admin':members.find(m=>m.username===me.username)?.role;
      if (!role)throw httpError(403);
      const html=await view[2](members);
      if(id===generation) $('view').innerHTML=html;
    } else {
      const html=await view[2]();
      if(id===generation){ $('view').innerHTML=html.html ?? html; if(html.after) await html.after(); }
    }
    if(id!==generation)return;
    if(current==='files') enableFilter();
  } catch(error) {
    if (id===generation) {
      $('view').innerHTML=empty(t('Could not load this view. Try refreshing.','Impossibile caricare la pagina. Prova ad aggiornare.'));
      fail(error);
    }
  } finally { if(id===generation)$('activity').hidden=true; }
}
window.addEventListener('hashchange',()=>{msg('');render();});

const nameLabel=()=>t('Name','Nome');
const stateLabel=()=>t('Status','Stato');
const sizeLabel=()=>t('Size','Dimensione');
const expiry=()=>t('Expires','Scadenza');
const roleLabel=()=>t('Role','Ruolo');
const save=()=>t('Save','Salva');
const revoke=()=>t('Revoke','Revoca');
const cancel=()=>t('Cancel','Annulla');
const slugField=(name,label,value='')=>input(name,label,'text',value,'required pattern="[a-z0-9][a-z0-9._\\-]{0,80}"');
const quotaInput=value=>input('quota_bytes',t('Bytes · blank for unlimited','Byte · vuoto per quota illimitata'),'number',value??'','min="0" max="9007199254740991"');
function usageStats(u) {
  return stats([t('Storage used','Spazio usato'),bytes(u.storage_bytes),
      u.quota_bytes?`<progress aria-label="${t('Storage used','Spazio usato')}" value="${Math.min(100,100*u.storage_bytes/u.quota_bytes)}" max="100"></progress>`:''],
    [t('Workspace quota','Quota dello spazio'),bytes(u.quota_bytes)],
    [t('Total uploaded','Totale caricato'),bytes(u.upload_bytes)],
    [t('Total downloaded','Totale scaricato'),bytes(u.ledger_totals.download_bytes || 0)]);
}
async function overview() {
  const [u,events,res]=await Promise.all(['/usage','/events','/reservations/stats'].map(path=>api(tenant(path))));
  return usageStats(u)+grid(
    panel(t('Storage allocation','Ripartizione spazio'),table([t('Data','Dati'),sizeLabel()],[
      [t('Files','File'),bytes(u.storage_breakdown.artifact_bytes)],
      ['OCI',bytes(u.storage_breakdown.oci_blob_bytes)],
      [t('Reserved','Prenotato'),bytes(res.reserved_bytes)]])),
    panel(t('Workspace access','Accesso allo spazio'),row(badge(role),esc(slug))+
      row(...['files','repositories','access','billing'].map(key=>btn(icon(key)+t(...routes[key]),()=>{location.hash=key;})))))+
    panel(t('Latest uploads','Ultimi caricamenti'),table([t('Date','Data'),t('Reference','Riferimento'),sizeLabel()],
      events.map(e=>[when(e.created_at),esc(e.reference),bytes(e.bytes)])));
}
async function upload(file,visibility,existing) {
  if(existing&&!confirm(t('Replace ','Sostituire ')+existing.name+'?'))return;
  const target=tenant('/artifacts/'+enc(existing?.name||file.name))+(existing?'':'?visibility='+enc(visibility));
  const body=new FormData();
  body.append('file',file);
  const output=existing?$('replaceStatus'):$('uploadStatus');
  await new Promise((resolve,reject)=>{
    const xhr=new XMLHttpRequest();
    xhr.open(existing?'PUT':'POST',target);
    xhr.setRequestHeader('Authorization','Bearer '+token);
    if(existing)xhr.setRequestHeader('If-Match',existing.sha256);
    xhr.upload.onprogress=e=>{
      if(e.lengthComputable && output)output.textContent=t('Uploading','Caricamento')+' · '+Math.round(e.loaded*100/e.total)+'%';
    };
    xhr.onload=()=>{
      if(output)output.textContent='';
      if(xhr.status>=200 && xhr.status<300) resolve();
      else {
        if(xhr.status===401)logout();
        reject(httpError(xhr.status,xhr.response?.detail));
      }
    };
    xhr.onerror=()=>reject(new TypeError());
    xhr.responseType='json';
    xhr.send(body);
  });
  await changed(t('File uploaded','File caricato'));
}
function enableFilter() {
  $('fileSearch').oninput=e=>{
    const term=e.target.value.toLocaleLowerCase();
    document.querySelectorAll('#artifacts tbody tr').forEach(tr=>{
      tr.hidden=!tr.cells[0].textContent.toLocaleLowerCase().includes(term);
    });
  };
}
async function cleanup(path,values,question) {
  const preview=await api(path,'POST',{...values,dry_run:true});
  if(!preview.matched)return msg(t('No eligible records','Nessun elemento idoneo'));
  await mutate(path,'POST',{...values,dry_run:false},question+' '+num(preview.matched)+'?');
}
async function files() {
  const [items,trash,shared]=await Promise.all([api(tenant('/artifacts')),owner()?api(tenant('/trash')):[],api(tenant('/mirrors'))]);
  const uploadBox=write()?panel(t('Upload file','Carica file'),form('uploadForm',
    fields(input('file',t('Choose file','Scegli file'),'file','','required id="file"'),
      select('visibility',t('Visibility','Visibilità'),['private','public']),submit(t('Upload','Carica')))+
      '<output id="uploadStatus"></output>',d=>upload(d.file,d.visibility))):'';
  const list=items.map(f=>{
    const replace=()=>dialog(t('Replace file','Sostituisci file'),form('replaceFile',
      input('file',esc(f.name),'file')+'<output id="replaceStatus"></output>'+submit(t('Replace','Sostituisci')),
      d=>upload(d.file,null,f)));
    const remove=()=>mutate(tenant('/artifacts/'+enc(f.name)),'DELETE',undefined,
      t('Move to trash','Spostare nel cestino')+' · '+f.name+'?',{'If-Match':f.sha256});
    return [esc(f.name),bytes(f.size),badge(f.visibility),details('SHA-256','<code>'+esc(f.sha256)+'</code>'),
      buttons(getButton('/files/'+pathOf(slug,f.name),f.name),
        owner()?btn(t('Replace','Sostituisci'),replace)+btn(t('Trash','Elimina'),remove,'danger'):'')];
  });
  const inventory=panel(t('Artifacts','Artefatti')+' · '+items.length,
    input('q',t('Filter by name','Filtra per nome'),'search','','id="fileSearch"')+
    '<div id="artifacts">'+table([nameLabel(),sizeLabel(),t('Visibility','Visibilità'),t('Checksum','Impronta'),''],list)+'</div>');
  const archive=owner()?panel(t('Trash & retention','Cestino e conservazione'),
    hint(t('Deleted files can be restored for 30 days. Preview the count before confirming removal.',
      'I file eliminati si possono ripristinare per 30 giorni. Verifica il conteggio prima di confermare.'))+
    table([nameLabel(),sizeLabel(),t('Purge after','Eliminabile dal'),''],trash.map(f=>[
      esc(f.name),bytes(f.size),when(f.purge_after),btn(t('Restore','Ripristina'),()=>mutate(tenant('/trash/'+enc(f.id)+'/restore'),'POST',undefined,
        t('Restore','Ripristinare')+' '+f.name+'?'))]))+
    form('retention',fields(input('days',t('Files older than (days)','File più vecchi di (giorni)'),'number',30,'required min="1"'),
      submit(t('Preview transfer to trash','Anteprima spostamento nel cestino'),''),
      btn(t('Preview permanent purge','Anteprima eliminazione definitiva'),()=>cleanup(tenant('/trash/purge'),{},t('Permanently delete expired entries','Eliminare definitivamente gli elementi scaduti')),'danger')),
      d=>cleanup(tenant('/retention'),{older_than_days:Number(d.days)},t('Move these files to trash','Spostare questi file nel cestino')))):'';
  const sharedList=panel(t('Shared mirrors','Mirror condivisi'),shared.mirrors.map(name=>btn(esc(name),async()=>{
    const root=tenant('/mirrors/'+enc(name));
    const data=await api(root+'/files');
    dialog(esc(name),table([nameLabel(),sizeLabel(),''],data.files.map(f=>[
      esc(f.path),bytes(f.size),getButton(root+'/download/'+pathOf(...f.path.split('/')),f.path.split('/').pop())])));
  })).join('') || empty());
  return uploadBox+inventory+archive+sharedList;
}
async function repositories() {
  const items=await api(tenant('/artifacts'));
  const eligible=items.filter(f=>f.visibility==='public' && /\.(deb|rpm)$/.test(f.name));
  const params=fields(slugField('project',t('Project','Progetto')),select('kind',t('Format','Formato'),[['apt','APT'],['rpm','RPM']]),
    slugField('channel',t('Channel','Canale'),'stable'),slugField('distribution',t('Distribution','Distribuzione')));
  const controls=write()?input('gpg_fingerprint',t('GPG fingerprint · optional','Impronta GPG · opzionale'),'text','','pattern="[A-Fa-f0-9]{40,64}"')+
    '<h3>'+t('Public packages','Pacchetti pubblici')+'</h3>'+
    (eligible.map(f=>`<label class="row"><input type="checkbox" name="packages" value="${esc(f.name)}">${esc(f.name)} · ${bytes(f.size)}</label>`).join('') ||
      hint(t('Upload a public .deb or .rpm file first.','Carica prima un file .deb o .rpm pubblico.'))):'';
  const listButton=btn(t('Show generations','Mostra generazioni'),async()=>{
    const f=$('publishForm');
    if(f.reportValidity())await showGenerations(Object.fromEntries(new FormData(f)));
  });
  return panel(t('APT and RPM publication','Pubblicazione APT e RPM'),
    form('publishForm',params+controls+row(listButton,write()&&eligible.length?submit(t('Publish','Pubblica')):''),
      async(d,f)=>{
        if (!write())return showGenerations(d);
        const names=new FormData(f).getAll('packages');
        if(!names.length || names.some(n=>!n.endsWith(d.kind==='apt'?'.deb':'.rpm')))throw Error(t('Select matching packages','Scegli pacchetti del formato indicato'));
        if(!confirm(t('Publish a new generation','Pubblicare una nuova generazione')+' · '+d.project+'?'))return;
        delete d.packages;
        await api(tenant('/publish'),'POST',{...d,gpg_fingerprint:d.gpg_fingerprint||null,artifact_names:names});
        await showGenerations(d);
        msg(t('Published','Pubblicazione completata'));
      }))+'<div id="generations"></div>';
}
async function showGenerations(d) {
  const root=tenant('/repositories/'+pathOf(d.project,d.kind,d.channel,d.distribution));
  const data=await api(root+'/generations');
  $('generations').innerHTML=panel(t('Generations','Generazioni')+' · '+esc(d.project+' / '+d.kind+' / '+d.channel+' / '+d.distribution),
    table([t('Generation','Generazione'),stateLabel(),''],data.generations.map(g=>[
      '<code>'+esc(g)+'</code>',g===data.current?badge('active'):'—',
      g===data.current || !write()?'':btn(t('Roll back','Ripristina'),async()=>{
        if(!confirm(t('Activate this generation','Attivare questa generazione')+' · '+g+'?'))return;
        await api(root+'/rollback/'+enc(g),'POST');
        await showGenerations(d);
      },'danger')])));
}
async function oci() {
  const root='/api/oci/'+enc(slug);
  const {repositories}=await api(root+'/repositories');
  const list=table([t('Repository','Repository'),t('Address','Indirizzo'),''],repositories.map(project=>[
    esc(project),'<code>'+esc([location.host,slug,project].join('/'))+'</code>',
    btn(t('Inspect','Ispeziona'),()=>inspectOCI(root,project))]));
  return panel(t('Container images','Immagini container'),list+
    hint(t('Use your registry client to push or pull an image.','Usa il client del registro per caricare o scaricare un’immagine.'))+
    '<code>'+esc('docker login '+location.host)+'</code>')+'<div id="image"></div>'+
    (write()?panel(t('Repository visibility','Visibilità repository'),form('visibility',fields(
      slugField('project',t('Project','Progetto')),select('visibility',t('Visibility','Visibilità'),['private','public']),submit(save())),
      d=>mutate(root+'/'+enc(d.project)+'/visibility','PUT',{visibility:d.visibility},
        t('Set visibility for ','Impostare la visibilità di ')+d.project+' · '+word(d.visibility)+'?'))):'')+
    (me.is_admin?panel(t('Replica from a configured registry','Replica da registro configurato'),form('replica',
      fields(input('name',t('Definition name','Nome definizione')),select('dry_run',t('Mode','Modalità'),[['true',t('Preview','Anteprima')],['false',t('Run replica','Esegui replica')]]),submit(t('Queue','Accoda'))),
      async d=>{if(d.dry_run==='false'&&!confirm(t('Start replication?','Avviare la replica?')))return;
        const job=await api('/api/admin/oci-replicas/'+enc(d.name)+'/run?dry_run='+d.dry_run,'POST');
        msg(t('Queued job','Attività accodata')+' #'+job.job_id);
      })):'');
}
async function inspectOCI(root,project) {
  const uri=root+'/'+pathOf(...project.split('/'));
  const data=await api(uri+'/lifecycle');
  const drop=ref=>write()?btn(t('Remove','Rimuovi'),async()=>{
    if(!confirm(t('Remove this reference','Rimuovere il riferimento')+' · '+ref+'?'))return;
    await api(uri+'/manifests/'+enc(ref),'DELETE');
    await inspectOCI(root,project);
  },'danger'):'';
  const gc=write()?form('gc',fields(input('seconds',t('Grace period (seconds)','Periodo di tolleranza (secondi)'),'number',86400,'min="60" max="31536000" required'),
    submit(t('Preview garbage collection','Anteprima pulizia blob'),'')),async d=>{
      const path=uri+'/gc?grace_seconds='+enc(d.seconds)+'&dry_run=';
      const preview=await api(path+'true','POST');
      if(!preview.eligible_blobs)return msg(t('No unreferenced blobs','Nessun blob orfano'));
      if(!confirm(t('Delete eligible blobs','Eliminare i blob idonei')+' · '+preview.eligible_blobs+' / '+bytes(preview.eligible_bytes)+'?'))return;
      const result=await api(path+'false','POST');
      await inspectOCI(root,project);
      msg(t('Blobs deleted','Blob eliminati')+' · '+result.deleted_blobs);
    }):'';
  const checks=write()?row(
    reportLink(t('Inventory','Inventario'),uri+'/integrity/summary'),
    reportLink(t('Blob checks','Verifica blob'),uri+'/integrity'),
    reportLink(t('Tag checks','Verifica tag'),uri+'/integrity/tags'),
    reportLink(t('Upload sessions','Sessioni di caricamento'),uri+'/uploads/maintenance'),
    btn(t('Clear expired uploads','Pulisci caricamenti scaduti'),async()=>{
      const path=uri+'/uploads/maintenance?dry_run=';
      const preview=await api(path+'true','POST');
      if(!preview.eligible_sessions)return msg(t('No expired uploads','Nessun caricamento scaduto'));
      if(!confirm(t('Delete expired uploads','Eliminare i caricamenti scaduti')+' · '+preview.eligible_sessions+' / '+bytes(preview.eligible_bytes)+'?'))return;
      const result=await api(path+'false','POST');
      msg(t('Sessions deleted','Sessioni eliminate')+' · '+result.deleted_sessions+' / '+bytes(result.reclaimed_bytes));
    },'danger')):'';
  if($('visibility'))$('visibility').elements.project.value=project;
  $('image').innerHTML=panel(esc(project)+' · '+data.blob_count+' blob · '+bytes(data.blob_bytes),
    table(['Tag','Digest',''],data.tags.map(x=>[esc(x.tag),esc(x.digest),drop(x.tag)]))+
    table(['Manifest',sizeLabel(),''],data.manifests.map(x=>[esc(x.digest),bytes(x.size),drop(x.digest)]))+checks+gc);
}
const roleChoices=['reader','publisher','maintainer','owner'];
function quotaEditor(name,value,path) {
  dialog(t('Change quota','Modifica quota')+' · '+esc(name),form('quotaForm',quotaInput(value)+submit(save()),
    d=>mutate(path,'PATCH',{quota_bytes:d.quota_bytes===''?null:Number(d.quota_bytes)},t('Change quota for','Modificare la quota di')+' '+name+'?')));
}
async function access(members) {
  const [u,res]=await Promise.all([api(tenant('/usage')),api(tenant('/reservations'))]);
  const canEdit=owner();
  const add=canEdit?form('addMember',fields(input('username',t('Username','Nome utente')),select('role',roleLabel(),roleChoices),submit(t('Add member','Aggiungi membro'))),
    d=>mutate(tenant('/members'),'POST',d)):'';
  const list=members.map(member=>{
    const path=tenant('/members/'+enc(member.user_id));
    const edit=()=>dialog(esc(member.username),form('memberRole',select('role',roleLabel(),roleChoices,member.role)+submit(save()),
      d=>mutate(path,'PATCH',d,t('Change role for','Cambiare il ruolo di')+' '+member.username+'?')));
    return [esc(member.username),badge(member.role),canEdit?buttons(btn(t('Change role','Cambia ruolo'),edit),
      btn(t('Remove','Rimuovi'),()=>mutate(path,'DELETE',undefined,t('Remove member','Rimuovere il membro')+' '+member.username+'?'),'danger')):''];
  });
  const reserve=write()?form('reserve',fields(input('bytes',t('Bytes','Byte'),'number',1,'required min="1"'),input('ttl_seconds',t('Lifetime (seconds)','Durata (secondi)'),'number',1800,'required min="30" max="86400"'),
    submit(t('Reserve space','Prenota spazio'))),d=>mutate(tenant('/reservations'),'POST',{bytes:+d.bytes,ttl_seconds:+d.ttl_seconds,key:randomKey()})):'';
  const retire=me.is_admin&&slug!=='default'?btn(t('Retire empty workspace','Dismetti spazio vuoto'),async()=>{
    if(prompt(t('Type the workspace name to retire it','Digita il nome dello spazio da dismettere')+' · '+slug)!==slug)return;
    await api(tenant('/retire'),'POST',{confirm_slug:slug});
    await readTenants('');
    await changed();
  },'danger'):'';
  return usageStats(u)+row(me.is_admin?btn(t('Change workspace quota','Modifica quota dello spazio'),
    ()=>quotaEditor(slug,u.quota_bytes,tenant('/quota'))):'',retire)+
    panel(t('Members','Membri'),add+table([t('Username','Nome utente'),roleLabel(),''],list))+
    panel(t('Storage reservations','Prenotazioni di spazio'),reserve+
      table([sizeLabel(),stateLabel(),expiry(),''],res.map(r=>{
        const path=tenant('/reservations/'+enc(r.id));
        return [bytes(r.bytes),badge(r.state),when(r.expires_at),write()&&r.state==='reserved'?buttons(
          btn(t('Commit','Conferma'),()=>mutate(path+'/commit','POST',undefined,t('Commit reservation?','Confermare la prenotazione?'))),
          btn(cancel(),()=>mutate(path,'DELETE',undefined,t('Cancel reservation?','Annullare la prenotazione?')),'danger')):''];
      })));
}
function tokenState(c) {
  const until=/[Zz]|[+-]\d\d:\d\d$/.test(c.expires_at)?c.expires_at:c.expires_at+'Z';
  return badge(c.revoked?'revoked':new Date(until).getTime()<=Date.now()?'expired':'active');
}
async function issue(path,data) {
  const result=await api(path,'POST',data);
  await render();
  dialog(t('Copy this token now','Copia subito il token'),hint(t('It will not be displayed again.','Non verrà mostrato di nuovo.'))+
    '<textarea id="secret" readonly spellcheck="false">'+esc(result.token)+'</textarea>'+
    btn(t('Copy token','Copia token'),async b=>{
      $('secret').select();
      if(navigator.clipboard){
        await navigator.clipboard.writeText($('secret').value);
        b.textContent=t('Copied','Copiato');
      }else b.textContent=t('Use the copy shortcut','Usa la scorciatoia per copiare');
    },'primary'));
}
async function credentials() {
  const ci=tenant('/credentials'),dav='/api/me/dav-tokens';
  const [keys,mounts]=await Promise.all([write()?api(ci):[],api(dav)]);
  const label=t('Label','Etichetta');
  const duration=input('lifetime_minutes',t('Lifetime (minutes)','Durata (minuti)'),'number',60,'required min="1" max="43200"');
  const drop=(path,c)=>c.revoked?'':btn(revoke(),()=>mutate(path+'/'+enc(c.id),'DELETE',undefined,t('Revoke token','Revocare il token')+' · '+c.label+'?'),'danger');
  const block=write()?panel(t('CI credentials','Credenziali CI'),
    form('issueCI',fields(input('label',label),select('scope',t('Scope','Ambito'),['read','upload','publish']),duration,submit(t('Issue token','Genera token'))),
      d=>issue(ci,{...d,lifetime_minutes:+d.lifetime_minutes}))+
    table([label,t('Scope','Ambito'),expiry(),stateLabel(),''],keys.map(c=>[esc(c.label),esc(word(c.scope)),when(c.expires_at),tokenState(c),drop(ci,c)]))):'';
  return block+panel(t('Personal read-only mounts','Accessi personali in sola lettura'),
    hint(t('The new token is restricted to this workspace. Other personal tokens are listed below.','Il nuovo token è limitato a questo spazio. Sotto trovi anche gli altri token personali.'))+
    form('issueDAV',fields(input('label',label),select('protocol',t('Protocol','Protocollo'),[['dav','WebDAV'],['sftp','SFTP']]),duration,
      input('projects',t('Projects · comma-separated, optional','Progetti · separati da virgola, opzionale'),'text','',''),submit(t('Issue token','Genera token'))),
      d=>issue(dav,{...d,lifetime_minutes:+d.lifetime_minutes,tenants:[slug],projects:d.projects.split(',').map(p=>p.trim()).filter(Boolean)}))+
    table([label,t('Protocol','Protocollo'),t('Workspaces','Spazi'),expiry(),stateLabel(),''],
      mounts.map(c=>[esc(c.label),c.protocol==='sftp'?'SFTP':c.protocol==='dav'?'WebDAV':'—',esc(c.tenants.join(', ')),when(c.expires_at),tokenState(c),drop(dav,c)])));
}
async function account() {
  return grid(panel(esc(me.username),badge(me.is_admin?'admin':'user')+btn(t('Sign out on all devices','Esci da tutti i dispositivi'),async()=>{
    if(!confirm(t('Revoke all sessions?','Revocare tutte le sessioni?')))return;
    await api('/api/me/logout','POST');
    logout();
  },'danger')),panel(t('Change password','Cambia password'),form('password',
    input('current_password',t('Current password','Password attuale'),'password','','required autocomplete="current-password"')+
    input('new_password',t('New password · 12 characters minimum','Nuova password · almeno 12 caratteri'),'password','','required minlength="12" autocomplete="new-password"')+
    submit(save()),async d=>{await api('/api/me/password','POST',d); logout(); msg(t('Password updated. Sign in again.','Password aggiornata. Accedi di nuovo.'));})));
}

function reportLink(label,path) {
  async function show(after) {
    const data=await api(after ? path+'?after='+enc(after) : path);
    const cursor=data.next_cursor || data.next;
    dialog(label,raw(data)+(cursor?btn(t('Next page','Pagina successiva'),()=>show(cursor)):''));
  }
  return btn(label,()=>show());
}
function totals(doc) {
  return table([t('Metric','Metrica'),t('Quantity','Quantità'),t('Amount','Importo')],doc.lines.map(line=>[
    esc(word(line.metric)),num(line.quantity),Number(line.amount_eur).toLocaleString(locale,{maximumFractionDigits:6})+' EUR']))+
    (doc.tax_eur!==undefined?row(t('Subtotal','Imponibile'),money(doc.subtotal_eur),
      t('Tax','Imposta')+' ('+num(doc.tax_rate_percent)+'%)',money(doc.tax_eur)):'')+
    row('<strong>'+t('Total','Totale')+' · '+money(doc.total_eur)+'</strong>');
}
function xmlInvoice(path,headers) {
  function party(prefix,title) {
    return '<h3>'+title+'</h3>'+fields(
      input(prefix+'name',t('Company name','Denominazione'),'text','','required maxlength="80"'),
      input(prefix+'vat',t('Italian VAT number','Partita IVA italiana'),'text','','required pattern="[0-9]{11}"'),
      input(prefix+'address',t('Address','Indirizzo'),'text','','required maxlength="60"'),
      input(prefix+'postcode',t('Postal code','CAP'),'text','','required pattern="[0-9]{5}"'),
      input(prefix+'city',t('City','Comune'),'text','','required maxlength="60"'),
      input(prefix+'province',t('Province','Provincia'),'text','','required pattern="[A-Z]{2}"'));
  }
  return details('FatturaPA XML',hint(t('Local TD01 export for Italian VAT holders, RF01. No signature or transmission.',
    'Esportazione locale TD01 per titolari di partita IVA italiana, RF01. Nessuna firma o trasmissione.'))+
    form('invoiceXML',party('s_',t('Supplier','Fornitore'))+party('b_',t('Customer','Cliente'))+fields(
      input('number',t('Invoice number','Numero fattura'),'text','','required maxlength="20"'),
      input('issued',t('Invoice date','Data fattura'),'date','','required'),
      input('sequence',t('File sequence','Progressivo invio'),'text','','required maxlength="5"'),
      select('format',t('Format','Formato'),[['FPR12','FPR12'],['FPA12','FPA12']]),
      input('recipient',t('Recipient code','Codice destinatario'),'text','','required maxlength="7"'),
      select('collection',t('VAT collection','Esigibilità IVA'),[['I',t('Immediate','Immediata')],['D',t('Deferred','Differita')],['S',t('Split payment','Scissione dei pagamenti')]]),
      submit(t('Download unsigned XML','Scarica XML non firmato'))),async d=>{
        const payload={seller:{},buyer:{}};
        for(const [k,v] of Object.entries(d)) {
          if(k.startsWith('s_'))payload.seller[k.slice(2)]=v;
          else if(k.startsWith('b_'))payload.buyer[k.slice(2)]=v;
          else payload[k]=v;
        }
        const response=await request(path+'/fatturapa.xml','POST',payload,headers);
        saveBlob(await response.blob(),'IT'+payload.seller.vat+'_'+payload.sequence+'.xml');
      }));
}
async function inspectDraft(id) {
  const path=tenant('/billing/drafts/'+enc(id));
  const [draft,review,receipts]=await Promise.all([api(path),api(path+'/review'),api(path+'/receipts')]);
  const headers={'If-Match-Digest':review.head_sha256};
  const action=(key,label)=>btn(label,async()=>{
    if(!confirm(label+' #'+id+'?'))return;
    await api(path+'/review?action='+key,'POST',undefined,headers);
    await inspectDraft(id);
  },key==='void'?'danger':'primary');
  const controls=write()?row(review.state==='draft'?action('reviewed',t('Mark as reviewed','Segna come revisionata')):'',
    review.state!=='void'?action('void',t('Void draft','Annulla bozza')):''):'';
  const single=form('recordReceipt',fields(input('reference',t('External reference','Riferimento esterno')),
    input('amount_minor',t('Cents (EUR)','Centesimi (EUR)'),'number','','required min="1"'),submit(t('Record','Registra'))),
    async d=>{
      if(!confirm(t('Record this external reference?','Registrare questo riferimento esterno?')))return;
      await api(path+'/receipts?'+query(d),'POST');
      await inspectDraft(id);
    });
  const batch=form('batch',
    '<label>'+t('Receipt list (JSON)','Elenco ricevute (JSON)')+
    `<textarea required name="data" placeholder='[{"reference":"…","amount_minor":100,"currency":"EUR","source":"external"}]'></textarea></label>`+
    submit(t('Preview batch','Anteprima gruppo'),''),async d=>{
      const entries=JSON.parse(d.data);
      const preview=await api(path+'/receipts/batch/preview','POST',entries,headers);
      if(!confirm(t('Record new references','Registrare nuovi riferimenti')+' · '+preview.new_count+'?'))return;
      await api(path+'/receipts/batch','POST',entries,{...headers,'If-Match-Preview':preview.sha256});
      await inspectDraft(id);
    });
  dialog(t('Draft','Bozza')+' #'+id,badge(review.state)+totals(draft.document)+controls+
    row(getButton(path+'/document.json','draft-'+id+'.json','JSON'),reportLink(t('Settlement','Saldo'),path+'/settlement'))+
    table([t('Reference','Riferimento'),t('Minor units','Unità minori'),'ISO'],receipts.receipts.map(x=>[esc(x.reference),num(x.amount_minor),esc(x.currency)]))+
    (write()&&review.state==='reviewed'?single+details(t('Record a batch','Registrazione multipla'),batch):'')+
    (me.is_admin&&review.state==='reviewed'?xmlInvoice(path,headers):'')+
    details(t('Review history','Cronologia revisioni'),raw(review)));
}
function draftList(data,path) {
  const rows=data.drafts.map(d=>['#'+d.id,when(d.created_at),esc(d.document.plan),money(d.document.total_eur),
    btn(t('Details','Dettagli'),()=>inspectDraft(d.id))]);
  return table(['ID',t('Created','Creazione'),t('Plan','Piano'),t('Total','Totale'),''],rows)+
    row(data.has_more?btn(t('Next','Avanti'),async()=>{
      const next=await api(path+'?'+query({after_id:data.next_after_id,through_id:data.through_id}));
      $('drafts').innerHTML=draftList(next,path);
    }):'',btn(t('First page','Prima pagina'),render));
}
async function commercialSandbox() {
  const root='/api/admin/sandbox/'+enc(slug);
  const title=t('Subscription sandbox','Simulazione abbonamenti');
  let data;
  try {
    data=await api(root);
  } catch(error) {
    if(error.name==='AbortError'||!me)throw error;
    return panel(title,hint(t('Simulation unavailable. Refresh to retry.','Simulazione non disponibile. Aggiorna per riprovare.')));
  }
  if(data.mode!=='sandbox')return panel(title,hint(t('Simulation unavailable','Simulazione non disponibile')));
  const labels={
    create:t('Create test subscription','Crea abbonamento di prova'),
    renew:t('Renew','Rinnova'),fail:t('Simulate failed payment','Simula pagamento fallito'),
    cancel:t('Cancel subscription','Annulla abbonamento'),refund:t('Refund last period and close','Rimborsa ultimo periodo e chiudi'),
    invoice_accept:t('Accept invoice','Accetta fattura'),invoice_reject:t('Reject invoice','Rifiuta fattura')
  };
  const pending=new Map();
  async function send(path,payload,question) {
    if(question&&!confirm(question))return;
    // A retry after a transport failure must not create another simulated charge.
    const key=path+'|'+(payload.action||payload.plan);
    if(!pending.has(key))pending.set(key,randomKey());
    await api(root+'/subscriptions'+path,'POST',{...payload,request_id:pending.get(key)});
    await changed(t('Simulation updated','Simulazione aggiornata'));
  }
  const actionForm=s=>{
    const allowed=[];
    if(['active','past_due'].includes(s.status))allowed.push('renew','fail','cancel');
    if(['active','past_due','cancelled'].includes(s.status)&&s.paid_cents>0) {
      allowed.push('refund');
      if(['pending','rejected'].includes(s.invoice_status))allowed.push('invoice_accept','invoice_reject');
    }
    if(!allowed.length)return '—';
    return form('simulate-'+esc(s.id),
      select('action',t('Test event','Evento di prova'),allowed.map(a=>[a,labels[a]]))+
      submit(t('Simulate','Simula'),''),d=>send('/'+enc(s.id)+'/simulate',d,labels[d.action]+' · #'+s.id+'?'));
  };
  const subscriptions=table(['ID',t('Plan','Piano'),t('Per period','A periodo'),stateLabel(),
    t('Cycles','Cicli'),t('Paid','Pagato'),t('Invoice','Fattura'),''],
    data.subscriptions.map(s=>['#'+esc(s.id),esc(s.plan),money(s.amount_cents/100),badge(s.status),
      num(s.cycles),money(s.paid_cents/100),row(badge(s.invoice_status),
        getButton(root+'/subscriptions/'+enc(s.id)+'/invoice','NON_FISCAL-'+s.id+'.json',
          t('Non-fiscal JSON','JSON non fiscale'))),actionForm(s)]));
  const eventLabels={
    start:t('Subscription started','Abbonamento avviato'),renew:t('Renewal','Rinnovo'),fail:t('Payment failed','Pagamento fallito'),
    cancel:t('Cancellation','Annullamento'),refund:t('Refund','Rimborso'),
    invoice_accept:t('Invoice accepted','Fattura accettata'),invoice_reject:t('Invoice rejected','Fattura rifiutata')
  };
  const events=table(['ID',t('Subscription','Abbonamento'),t('Date','Data'),t('Event','Evento'),stateLabel()],
    data.events.map(e=>['#'+esc(e.id),'#'+esc(e.subscription_id),when(e.received_at),
      esc(Object.hasOwn(eventLabels,e.action)?eventLabels[e.action]:e.action),badge(e.status)]));
  const create=form('sandboxCreate',fields(
    select('plan',t('Test plan','Piano di prova'),[['starter','Starter · '+money(10)],['team','Team · '+money(49)]]),
    submit(labels.create)),d=>send('',d));
  return panel(title,
    hint(t('Test data only. No charges, refunds or invoices are sent to external services.',
      'Solo dati di prova. Addebiti, rimborsi e fatture restano nella simulazione.'))+
    row(t('Reconciliation','Riconciliazione'),badge(data.reconciled?'reconciled':'mismatch'))+
    create+'<div id="subscriptions">'+subscriptions+'</div>'+
    details(t('Simulated events','Eventi simulati')+' · '+num(data.events.length),'<div id="sandboxEvents">'+events+'</div>'));
}
async function stripePanel() {
  const cfg=await api('/api/admin/settings/payments');
  if (!cfg.enabled) return '';
  const root='/api/admin/stripe/'+enc(slug);
  const checkout=form('stripeCheckout', fields(select('plan',t('Plan','Piano'),['starter','team']),
    submit(t('Open test checkout','Apri pagamento di prova'))), async d=>{
    const ref='ps_test_'+slug+'_'+d.plan;
    const request_id=sessionStorage.getItem(ref)||crypto.randomUUID();
    sessionStorage.setItem(ref,request_id);
    const result=await api(root+'/checkout','POST',{plan:d.plan,request_id});
    if (result.mode!=='test'||new URL(result.url).origin!=='https://checkout.stripe.com')throw httpError(409);
    location.assign(result.url);
  });
  const sync=btn(t('Check subscription','Verifica abbonamento'),async()=>{
    const r=await api(root+'/reconcile','POST');
    if(['expired','canceled','incomplete_expired'].includes(r.state))sessionStorage.removeItem('ps_test_'+slug+'_'+r.plan);
    msg(t('Stripe test status','Stato di prova Stripe')+' · '+r.state);
  });
  return panel(t('Stripe test mode','Modalità di prova Stripe'),hint(t('Use test data only. No real charge.',
    'Usare solo dati di prova. Nessun addebito reale.'))+checkout+sync);
}
async function billing() {
  const path=tenant('/billing');
  const [plans,estimate,drafts,ledger,sandbox,stripe]=await Promise.all([
    api('/api/billing/plans'),api(path+'/estimate'),api(path+'/drafts'),api(tenant('/ledger')),me.is_admin?commercialSandbox():'',me.is_admin?stripePanel():''
  ]);
  const plan=select('plan',t('Plan','Piano'),Object.keys(plans.plans));
  const today=new Date(),start=new Date(Date.UTC(today.getUTCFullYear(),today.getUTCMonth(),1));
  const end=new Date(Date.UTC(today.getUTCFullYear(),today.getUTCMonth()+1,1));
  const date=d=>d.toISOString().slice(0,10);
  const quote=form('estimate',fields(plan,submit(t('Calculate','Calcola'))),async d=>{
    $('totals').innerHTML=totals(await api(path+'/estimate?'+query(d)));
  })+'<div class="stack" id="totals">'+totals(estimate)+'</div>';
  const idempotency=new Map();
  const draft=form('newDraft',fields(input('start',t('From (UTC)','Da (UTC)'),'date',date(start)),
    input('end',t('Until, exclusive (UTC)','Fino a, escluso (UTC)'),'date',date(end)),plan,
    input('tax_rate',t('Tax rate (%)','Aliquota (%)'),'number',0,'required min="0" max="100" step="0.01"'))+
    submit(t('Preview','Anteprima')),async d=>{
      const params=query({...d,start:d.start+'T00:00:00Z',end:d.end+'T00:00:00Z'}).toString();
      const doc=await api(path+'/preview?'+params);
      if(!idempotency.has(params))idempotency.set(params,randomKey());
      dialog(t('Non-fiscal preview','Anteprima non fiscale'),totals(doc)+
        (write()?btn(t('Save draft','Salva bozza'),async()=>{
          await api(path+'/drafts?'+params,'POST',undefined,{'Idempotency-Key':idempotency.get(params)});
          await changed();
        },'primary'):''));
    });
  return hint(t('Simulated usage charges in EUR. No invoice or payment is issued.',
    'Simulazione dei costi in EUR. Non genera fatture o pagamenti.'))+
    grid(panel(t('Cumulative estimate','Stima cumulativa'),quote),panel(t('Period statement','Prospetto del periodo'),draft))+
    panel(t('Saved drafts','Bozze salvate'),'<div id="drafts">'+draftList(drafts,path+'/drafts')+'</div>')+
    stripe+(sandbox?'<div id="sandbox">'+sandbox+'</div>':'')+
    panel(t('Reports and exports','Report ed esportazioni'),row(
      getButton(path+'/statement.csv','statement.csv',t('Statement CSV','Prospetto CSV')),
      getButton(path+'/audit.csv','audit.csv','Audit CSV'),
      getButton(path+'/portfolio/snapshot?include_evidence=true','portfolio.json',t('Portfolio JSON','Portafoglio JSON')),
      reportLink(t('Reconciliation','Riconciliazione'),path+'/reconciliation'),
      reportLink(t('Receipts','Ricevute'),path+'/receipts/ledger'),reportLink('Audit JSON',path+'/audit')))+
    panel(t('Latest ledger entries','Ultime registrazioni'),table([t('Metric','Metrica'),t('Quantity','Quantità'),t('Event key','Chiave evento')],
      ledger.map(e=>[esc(word(e.kind)),num(e.quantity),esc(e.event_key)])));
}
async function users() {
  const limitsPath='/api/admin/settings/limits';
  const paymentsPath='/api/admin/settings/payments';
  const [records,cfg,payments]=await Promise.all([api('/api/users'),api(limitsPath),api(paymentsPath)]);
  const paymentSettings=panel(t('Paid plans','Piani a pagamento'),
    hint(payments.enabled?t('Stripe test mode enabled. No real charges.','Stripe in prova. Nessun addebito reale.'):
      t('Off. PackSphere runs free of charge.','Disattivati. PackSphere funziona gratuitamente.'))+
    (payments.configured?btn(payments.enabled?t('Disable paid plans','Disattiva piani a pagamento'):t('Enable test plans','Attiva piani di prova'),
      ()=>mutate(paymentsPath,'PATCH',{enabled:!payments.enabled},t('Change Stripe test mode?','Modificare la modalità di prova Stripe?'))):
      hint(t('To enable, configure Stripe test keys and prices on the server.','Per attivarli, configura chiavi e prezzi Stripe di prova sul server.'))));
  const add=form('newUser',fields(input('username',t('Username','Nome utente'),'text','','required minlength="3" maxlength="128"'),
    input('password',t('Initial password · 12+ characters','Password iniziale · 12+ caratteri'),'password','','required minlength="12" autocomplete="new-password"'),
    submit(t('Create user','Crea utente'))),d=>mutate('/api/users','POST',d));
  const limits=form('limits',fields(input('max_upload_bytes',t('Upload limit (bytes)','Limite caricamento (byte)'),'number',cfg.max_upload_bytes,'required min="1" max="107374182400"'),
    input('max_concurrent_jobs',t('Concurrent jobs','Attività simultanee'),'number',cfg.max_concurrent_jobs,'required min="1" max="128"'),
    input('default_user_quota_bytes',t('Default quota (bytes)','Quota predefinita (byte)'),'number',cfg.default_user_quota_bytes,'required min="1"'),submit(save())),
    d=>mutate(limitsPath,'PATCH',Object.fromEntries(Object.entries(d).map(([k,v])=>[k,Number(v)])),t('Update the server limits?','Aggiornare i limiti del server?')));
  const items=records.map(u=>{
    const path='/api/admin/users/'+u.id;
    const tools=btn(t('Manage','Gestisci'),()=>{
      const change=u.active?t('Disable account and revoke credentials','Disabilita account e revoca credenziali'):t('Enable account','Abilita account');
      const signout=t('Revoke sessions','Revoca sessioni');
      const remove=t('Permanently remove account','Elimina definitivamente account');
      dialog(esc(u.username),row(btn(t('Change quota','Modifica quota'),()=>quotaEditor(u.username,u.quota_bytes,path+'/quota')),
        ...(u.id===me.id?[]:[
          btn(signout,()=>mutate(path+'/revoke-sessions','POST',undefined,signout+' · '+u.username+'?')),
          btn(change,()=>mutate(path,'PATCH',{active:!u.active},change+' · '+u.username+'?')),
          btn(remove,()=>mutate(path,'DELETE',undefined,remove+' · '+u.username+'?'),'danger')
        ])));
    });
    return ['#'+u.id,esc(u.username),esc(word(u.is_admin?'admin':'user')),bytes(u.quota_bytes),
      badge(u.deleted?'deleted':u.active?'active':'disabled'),u.deleted?'':tools];
  });
  return panel(t('Create user','Crea utente'),add)+
    panel(t('Accounts','Account'),table(['ID',t('Username','Nome utente'),roleLabel(),'Quota',stateLabel(),''],items))+
    panel(t('Server limits','Limiti del server'),limits)+paymentSettings;
}
async function readiness() {
  const [health,ready]=await Promise.all(['/healthz','/readyz'].map(path=>api(path).catch(()=>({status:'unavailable'}))));
  return row('API',badge(health.status),t('Dependencies','Dipendenze'),badge(ready.status));
}
let jobStatus='', jobBefore=null;
async function operations() {
  const params=query({status:jobStatus,before:jobBefore,limit:26});
  const [m,page,status]=await Promise.all([api('/api/admin/metrics'),api('/api/admin/jobs?'+params),readiness()]);
  const jobs=page.slice(0,25);
  function showJobs(filter,before=null) {
    jobStatus=filter;
    jobBefore=before;
    return render();
  }
  const filters=row(select('jobStatus',stateLabel(),[['',t('All','Tutti')],'queued','running','failed','acknowledged','completed','cancelled'],jobStatus),
    btn(t('Filter','Filtra'),()=>showJobs(document.querySelector('[name=jobStatus]').value)),
    jobBefore?btn(t('Latest','Più recenti'),()=>showJobs(jobStatus)):'',
    page.length>25?btn(t('Older','Precedenti'),()=>showJobs(jobStatus,jobs.at(-1).id)):'');
  const rows=jobs.map(j=>{
    const path='/api/admin/jobs/'+j.id;
    const retry=btn(t('Retry','Riprova'),()=>mutate(path+'/retry','POST',undefined,t('Retry job','Riprovare attività')+' #'+j.id+'?'));
    const stop=btn(cancel(),()=>mutate(path+'/cancel','POST',undefined,t('Cancel job','Annullare attività')+' #'+j.id+'?'),'danger');
    const ack=btn(t('Acknowledge','Prendi in carico'),()=>mutate(path+'/acknowledge','POST',undefined,
      t('Checked the outcome? Acknowledge without repeating job','Esito verificato? Prendere in carico senza ripetere l’attività')+' #'+j.id+'?'));
    const diagnostic=j.last_error?(Object.hasOwn(states,j.last_error)?word(j.last_error):t('Inspect server logs','Controlla i log del server')):'—';
    return ['#'+j.id,esc(word(j.kind)),badge(j.status),num(j.attempts),esc(diagnostic),
      j.status==='failed'?(j.kind.startsWith('direct.')?ack:retry):j.status==='queued'?stop:''];
  });
  const alerts=m.alerts.length?hint(t('Active alerts','Avvisi attivi')+' · '+m.alerts.map(key=>esc(word(key))).join(', ')):'';
  return panel(t('Service readiness','Disponibilità servizio'),status+alerts)+
    stats([t('Available disk','Disco disponibile'),bytes(m.disk.free_bytes),'<small>'+bytes(m.disk.total_bytes)+' '+t('total','totali')+'</small>'],
      [t('Queued jobs','Attività in coda'),num(m.jobs.queued)],[t('Running','In corso'),num(m.jobs.running)],[t('Failed jobs','Attività fallite'),num(m.jobs.failed)])+
    panel(t('Operational checks','Controlli operativi'),table([t('Indicator','Indicatore'),t('Count','Conteggio')],[
      [t('Messages pending','Messaggi in attesa'),num(m.outbox.pending)],[t('Undelivered messages','Messaggi non recapitati'),num(m.outbox.dead_letter)],
      [t('Unconfirmed audit operations','Operazioni audit non confermate'),num(m.audit.unresolved)],
      [t('Ready backups','Backup disponibili'),num(m.backups.ready)],[t('Failed backups','Backup falliti'),num(m.backups.failed)]]))+
    panel(t('Job queue','Coda attività'),filters+table(['ID',t('Job','Attività'),stateLabel(),t('Attempts','Tentativi'),t('Diagnostic code','Codice diagnostico'),''],rows)+
    row(btn(t('Clear expired reservations','Pulisci prenotazioni scadute'),()=>mutate('/api/admin/reservations/cleanup','POST',undefined,
      t('Clear expired reservations?','Pulire le prenotazioni scadute?')))));
}
async function backups() {
  const root='/api/admin/backups';
  const [config,items,status]=await Promise.all([api(root+'/settings'),api(root),readiness()]);
  const rows=items.map(b=>{
    const path=root+'/'+b.id;
    const verify=btn(t('Verify','Verifica'),async()=>{
      const check=await api(path+'/verify');
      const ok=check.verified && check.size===b.size && check.sha256===b.sha256;
      dialog(esc(b.filename),badge(ok?'success':'failure')+'<code>SHA-256 · '+esc(check.sha256)+'</code>'+bytes(check.size));
    });
    const del=btn(t('Delete','Elimina'),()=>mutate(path,'DELETE',undefined,t('Delete backup','Eliminare il backup')+' '+b.filename+'?'),'danger');
    return [esc(b.filename),when(b.created_at),bytes(b.size),badge(b.state),buttons(verify,getButton(path+'/download',b.filename),del)];
  });
  const retention=async()=>{
    const preview=await api(root+'/cleanup?dry_run=true','POST');
    if(!preview.backup_ids.length)return msg(t('No expired backups','Nessun backup scaduto'));
    await mutate(root+'/cleanup?dry_run=false','POST',undefined,t('Permanently delete expired backups','Eliminare definitivamente i backup scaduti')+' · '+preview.backup_ids.length+'?');
  };
  return panel(t('Recovery checks','Controlli di ripristino'),status+
    hint(t('Verify the database backup before downloading. Restore into an isolated environment with the recovery CLI and validate the artifact store separately.',
      'Verifica il backup del database prima di scaricarlo. Usa la CLI di ripristino in un ambiente isolato e controlla separatamente gli artefatti.'))+
    details(t('Recovery tools','Strumenti di ripristino'),'<pre>packsphere-backup-restore --help\npacksphere-recovery-run --help\npacksphere-post-restore-smoke --help</pre>'))+
    panel(t('Database backups','Backup del database'),
      row(badge(config.enabled?'active':'disabled'),esc(word(config.backend)),esc(config.path),num(config.interval_hours)+' h',num(config.retention_days)+' '+t('days retained','giorni di conservazione'))+
      row(btn(t('Create now','Crea ora'),()=>mutate(root,'POST'),'primary','backupNow'),
        btn(t('Queue backup','Accoda backup'),()=>mutate('/api/admin/jobs/backup','POST')),btn(t('Apply retention','Applica conservazione'),retention,'danger'))+
      table([nameLabel(),t('Date','Data'),sizeLabel(),stateLabel(),''],rows));
}
async function mirrors() {
  // Publish controls and history together so the first Preview click is actionable.
  const [list,history]=await Promise.all([api('/api/admin/mirrors'),api('/api/admin/mirrors/jobs')]);
  const run=async(name,dry)=>{
    if(!dry&&!confirm(t('Run mirror','Eseguire il mirror')+' '+name+'?'))return;
    const job=await api('/api/admin/mirrors/'+enc(name)+'/run?dry_run='+dry,'POST');
    $('mirrorResult').textContent=t('Queued job','Attività accodata')+' #'+job.job_id;
    await refreshMirrorJobs();
  };
  const rows=list.map(m=>{
    const name=m.configuration.name;
    return [esc(name),esc(m.configuration.protocol),badge(m.status.status||'ready'),
      buttons(btn(t('Preview','Anteprima'),()=>run(name,true)),btn(t('Run','Esegui'),()=>run(name,false)))];
  });
  const editor=form('mirrorEditor','<label>'+t('Mirror definitions (JSON)','Definizioni mirror (JSON)')+
    '<textarea id="mirrorConfig" name="config" spellcheck="false" required placeholder=\'{"mirrors":[]}\'></textarea></label>'+
    hint(t('This replaces all definitions. Use protected file paths for credentials. The read-only view omits those paths.',
      'La modifica sostituisce tutte le definizioni. Usa percorsi di file protetti per le credenziali. La vista in lettura omette questi percorsi.'))+
    `<button type="submit" class="primary" id="mirrorSave">${save()}</button>`,async d=>{
      const data=JSON.parse(d.config);
      await mutate('/api/admin/mirrors','PUT',data,list.length?t('Replace all mirror definitions?','Sostituire tutte le definizioni mirror?'):null);
    });
  return panel(t('Configured mirrors','Mirror configurati'),'<div id="mirrorList">'+table([nameLabel(),t('Protocol','Protocollo'),stateLabel(),''],rows)+'</div>'+
    (list.length?details(t('View public configuration','Vedi configurazione pubblica'),raw(list.map(m=>m.configuration))):''))+
    panel(t('Job history','Cronologia attività'),'<div id="mirrorJobs">'+mirrorJobRows(history)+'</div><p id="mirrorResult" role="status"></p>'+
      row(btn(t('Refresh jobs','Aggiorna attività'),refreshMirrorJobs)))+
    panel(t('Configuration','Configurazione'),editor);
}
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
  const panel=$('mirrorJobs');
  if(!panel)return;
  const data=await api('/api/admin/mirrors/jobs');
  if(panel===$('mirrorJobs'))panel.innerHTML=mirrorJobRows(data);
}
function mirrorJobRows(data) {
  const root='/api/admin/mirrors/jobs';
  return data.jobs.map(job=>{
    const view=btn(t('Progress','Avanzamento'),async()=>{
      const report=await api(root+'/'+job.id+'/report');
      const progress=report.progress || {};
      dialog(t('Job report','Report attività')+' #'+job.id,
        row(badge(report.status),t('Attempts','Tentativi')+' · '+num(report.attempts))+
        stats([t('Files','File'),num(progress.files || 0)],
          [t('Downloaded','Scaricati'),bytes(progress.bytes_downloaded || 0)])+
        row(t('Updated','Aggiornato'),when(progress.updated_at))+
        details(t('Raw report','Report originale'),raw(report)));
    });
    const download=btn(t('Download report','Scarica report'),button => downloadMirrorReport(job.id, button));
    const retry=job.status==='failed'?btn(t('Retry','Riprova'),()=>mutate(root+'/'+job.id+'/retry','POST',undefined,
      t('Retry job','Riprovare attività')+' #'+job.id+'?')):'';
    return `<div class="item"><span>#${job.id} · ${esc(job.mirror)} · ${esc(word(job.status))} · ${t('Attempts','Tentativi')} ${num(job.attempts)}</span>${view}${download}${retry}</div>`;
  }).join('') || empty();
}
async function audit() {
  const root='/api/admin/audit';
  const [cfg,unresolved]=await Promise.all([api(root+'/settings'),api(root+'/unresolved')]);
  const review=event=>dialog(t('Manual review','Verifica manuale')+' #'+event.id,
    row(when(event.occurred_at),esc(event.method),esc(event.resource))+
    hint(t('Check the database, storage and worker logs before recording your decision. This adds an audit record and does not repeat the operation.',
      'Controlla database, archivio e log dei processi prima di registrare la decisione. La verifica aggiunge una voce di audit senza ripetere l’operazione.'))+
    form('manualReview',select('decision',t('Decision','Decisione'),[
      ['indeterminate',t('Indeterminate','Indeterminata')],['applied',t('Applied','Applicata')],['aborted',t('Aborted','Interrotta')]])+
      '<label class="row"><input type="checkbox" required>'+t('I have checked the evidence','Ho controllato le evidenze')+'</label>'+submit(save()),
      (d,f)=>mutate(root+'/unresolved/'+enc(event.id)+'/review?'+query(d),'POST',undefined,
        t('Record decision','Registrare la decisione')+' #'+event.id+' · '+f.elements.decision.selectedOptions[0].textContent+'?')));
  const pending=panel(t('Unconfirmed operations · first 100','Operazioni non confermate · prime 100'),
    table(['ID',t('Date','Data'),t('Method','Metodo'),t('Resource','Risorsa'),''],unresolved.map(e=>[
      '#'+e.id,when(e.occurred_at),esc(e.method),esc(e.resource),btn(t('Review','Verifica'),()=>review(e))])));

  let currentPage=1, active={};
  async function loadPage(page) {
    const data=await api(root+'?'+query({...active,page}));
    currentPage=data.page;
    $('auditResults').innerHTML=table([t('Date','Data'),t('Action','Azione'),t('Resource','Risorsa'),t('User ID','ID utente'),'HTTP',t('Outcome','Esito')],
      data.records.map(r=>[when(r.occurred_at),esc(r.action),esc(r.resource),esc(r.actor_id||'—'),esc(r.status_code),badge(r.outcome)]))+
      row(data.page>1?btn(t('Previous','Indietro'),()=>loadPage(currentPage-1)):'',
        num(data.page)+' / '+num(Math.max(1,data.pages))+' · '+num(data.total),data.page<data.pages?btn(t('Next','Avanti'),()=>loadPage(currentPage+1)):'');
  }
  const filters=form('auditFilters',fields(input('q',t('Search','Cerca'),'search','','maxlength="100"'),
    input('action',t('Action','Azione'),'text','','maxlength="80"'),
    input('since',t('Since (UTC)','Da (UTC)'),'datetime-local','',''),input('until',t('Until (UTC)','Fino a (UTC)'),'datetime-local','',''),
    select('outcome',t('Outcome','Esito'),[['',t('All','Tutti')],'success','denied','failure']),
    input('actor_id',t('User ID','ID utente'),'number','','min="1"'),input('tenant_id',t('Workspace ID','ID spazio'),'number','','min="1"'))+
    row(submit(t('Apply filters','Applica filtri')),
      btn(t('Export CSV','Esporta CSV'),()=>download(root+'/export?'+query(active),'packsphere-audit.csv')),
      btn(t('Summary','Riepilogo'),async()=>dialog(t('Summary','Riepilogo'),raw(await api(root+'/summary?'+query(active)))))),
    async data=>{
      for(const field of ['since','until']) if(data[field])data[field]+=':00Z';
      active=data;
      await loadPage(1);
    });
  const settings=form('auditSettings',fields(input('retention_days',t('Retention days','Giorni di conservazione'),'number',cfg.retention_days,'min="1" max="36500" required'),
    input('page_size',t('Rows per page','Righe per pagina'),'number',cfg.page_size,'min="1" max="100" required'),submit(save())),
    d=>mutate(root+'/settings','PATCH',{retention_days:+d.retention_days,page_size:+d.page_size},t('Apply audit policy?','Applicare i criteri di audit?')));
  const purge=form('purge',fields(select('mode',t('Policy','Criterio'),[['retention',t('Retention days','Giorni di conservazione')],['before',t('Before date','Prima della data')],['latest',t('Keep latest','Conserva ultimi')]]),
    input('date',t('Cutoff (UTC)','Data limite (UTC)'),'datetime-local','',''),input('count',t('Keep rows','Righe da conservare'),'number',1000,'min="0"'))+
    submit(t('Preview purge','Anteprima eliminazione'),'danger'),async d=>{
      if((d.mode==='before'&&!d.date)||(d.mode==='latest'&&!d.count))throw httpError(422);
      const args=d.mode==='before'?{before:d.date+':00Z'}:d.mode==='latest'?{keep_latest:d.count}:{};
      const preview=await api(root+'/purge?'+query({...args,dry_run:true}),'POST');
      if(!preview.eligible)return msg(t('No eligible records','Nessun elemento idoneo'));
      if(!confirm(t('Permanently delete audit records','Eliminare definitivamente i record audit')+' · '+preview.eligible+'?'))return;
      let removed=0;
      for(let i=0;i<200 && removed<preview.eligible;i++){
        const result=await api(root+'/purge?'+query({...args,dry_run:false,batch_size:Math.min(500,preview.eligible-removed)}),'POST');
        removed+=result.deleted;
        if(!result.remaining_eligible||!result.deleted)break;
      }
      await loadPage(1);
      msg(t('Records removed','Record eliminati')+' · '+removed);
    });
  return {html:panel(t('Activity','Attività'),filters+'<div class="stack" id="auditResults"></div>')+
    pending+grid(panel(t('Audit settings','Impostazioni audit'),settings),panel(t('Manual purge','Eliminazione manuale'),purge)),after:()=>loadPage(1)};
}
initialize();
