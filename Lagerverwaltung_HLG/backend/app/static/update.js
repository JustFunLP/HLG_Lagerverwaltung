/* Hinweis auf neue Programmversionen. Erscheint nur, wenn ein Update vorhanden ist. */
(()=>{
 const upBtn=document.getElementById('updateBtn'),thBtn=document.getElementById('themeBtn'),root=document.documentElement;
 const thLabel=()=>thBtn.title=root.dataset.theme==='dark'?'Zur hellen Ansicht wechseln':'Zur dunklen Ansicht wechseln';
 thBtn.onclick=()=>{let t=root.dataset.theme==='dark'?'light':'dark';if(t==='dark')root.dataset.theme=t;else delete root.dataset.theme;thLabel();fetch('/api/settings/theme',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({theme:t})}).catch(()=>{})};
 thLabel();
 function mark(s){
  let [k,t]=!s.enabled?['unknown','Updates gibt es nur im installierten Programm']:s.available?['new','Neue Version '+s.available+' verfügbar – zum Aktualisieren klicken']:s.check==='ok'?['ok','Programm ist aktuell (Version '+s.current+')']:s.check==='failed'?['unknown','Update-Status unbekannt, keine Verbindung – zum erneuten Prüfen klicken']:['unknown','Update-Status wird geprüft …'];
  upBtn.dataset.state=k;upBtn.title=t;upBtn.setAttribute('aria-label',t)
 }
 upBtn.onclick=async()=>{if(busy)return;hiddenFor=null;upBtn.title='Update-Status wird geprüft …';try{await fetch('/api/update/check',{method:'POST'})}catch{}poll()};
 let early=0,hiddenFor=null,box=null,busy=false,failures=0;
 const st=document.createElement('style');
 st.textContent='.update-box{position:fixed;right:22px;bottom:22px;z-index:9999;width:330px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-left:3px solid var(--red);border-radius:5px;box-shadow:0 8px 28px rgba(0,0,0,.18);padding:15px 17px;font-size:13px}.update-box strong{display:block;font-size:14px;margin-bottom:4px}.update-box p{margin:0 0 12px;color:var(--muted);line-height:1.45}.update-box .update-actions{display:flex;gap:8px;justify-content:flex-end}';
 document.head.appendChild(st);
 function draw(title,text,buttons){
  if(!box){box=document.createElement('div');box.className='update-box';box.setAttribute('role','status');document.body.appendChild(box)}
  box.replaceChildren();
  let h=document.createElement('strong');h.textContent=title;let p=document.createElement('p');p.textContent=text;box.append(h,p);
  if(buttons.length){let a=document.createElement('div');a.className='update-actions';buttons.forEach(([t,c,f])=>{let b=document.createElement('button');b.className='btn '+c;b.textContent=t;b.onclick=f;a.appendChild(b)});box.appendChild(a)}
 }
 function hide(){if(box){box.remove();box=null}}
 async function install(){
  if(!document.getElementById('modal').classList.contains('hidden')&&!confirm('Es ist noch ein Fenster geöffnet. Nicht gespeicherte Eingaben gehen beim Update verloren. Trotzdem aktualisieren?'))return;
  try{let r=await fetch('/api/update/install',{method:'POST'});if(!r.ok)throw 0;busy=true;failures=0;poll()}catch{draw('Update nicht möglich','Bitte später erneut versuchen.',[['Schließen','secondary',hide]])}
 }
 async function poll(){
  let s;
  try{s=await(await fetch('/api/update/status',{cache:'no-store'})).json();failures=0}catch{if(busy&&++failures<200)setTimeout(poll,1000);return}
  mark(s);if((!s.enabled||s.check==='unknown')&&early++<15)setTimeout(poll,2000);
  if(!s.enabled)return;
  if(s.status==='downloading'||s.status==='starting'){busy=true;draw('Update auf Version '+s.available,s.status==='starting'?'Wird installiert. Das Programm startet gleich neu …':'Wird heruntergeladen … '+s.progress+' %',[]);setTimeout(poll,700);return}
  busy=false;
  if(s.status==='error'){draw('Update nicht möglich',s.error,[['Später','secondary',()=>{hiddenFor=s.available;hide()}],['Erneut versuchen','primary',install]]);return}
  if(s.available&&s.available!==hiddenFor)draw('Neue Version '+s.available+' verfügbar',(s.notes?s.notes+' ':'')+'Dein Bestand bleibt erhalten.',[['Später','secondary',()=>{hiddenFor=s.available;hide()}],['Jetzt aktualisieren','primary',install]]);
  else hide();
 }
 setTimeout(poll,600);setInterval(()=>{if(!busy)poll()},30000);
})();
