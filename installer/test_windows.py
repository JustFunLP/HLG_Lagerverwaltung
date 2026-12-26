"""Prüft auf Windows: Installation, laufendes Programm, Update im Betrieb, Übernahme des alten Bestands."""
import hashlib, http.server, json, os, shutil, sqlite3, subprocess, sys, threading, time, urllib.request
from pathlib import Path
R=Path(__file__).resolve().parents[1]; SRC=R/'Lagerverwaltung_HLG/backend/app'; L=Path(os.environ['LOCALAPPDATA'])
DATA=L/'HLG Lagerverwaltung'; EXE=L/'Programs/HLG Lagerverwaltung/HLG_Lager.exe'; WEB=R/'build/web'; WEB.mkdir(parents=True,exist_ok=True)
SHOT=R/'build/bilder'; SHOT.mkdir(exist_ok=True)
U='http://127.0.0.1:8765'
os.environ.update(HLG_PORT='8765',HLG_UPDATE_URL='http://127.0.0.1:9777/',HLG_UPDATE_INTERVALL='3')
def get(p,raw=False,**k):
    r=urllib.request.urlopen(urllib.request.Request(U+p,**k),timeout=20).read(); return r if raw else json.loads(r)
def wait(f,s=60,what=''):
    end=time.time()+s
    while time.time()<end:
        try:
            v=f()
            if v: return v
        except OSError: pass
        time.sleep(.5)
    log=DATA/'protokoll.log'; print(log.read_text(encoding='utf-8') if log.exists() else 'kein Protokoll'); shot('fehler'); raise SystemExit('FEHLER: '+what)
def ok(c,t):
    print(('OK      ' if c else 'FEHLER  ')+t,flush=True)
    if not c: raise SystemExit(1)
def shot(n):
    from PIL import ImageGrab
    try: ImageGrab.grab().save(SHOT/f'{n}.png')
    except Exception as e: print('Bild',e)
def rows(db):
    c=sqlite3.connect(db); r={t:c.execute(f'select * from {t} order by id').fetchall() for t in ('categories','items','item_units')}; c.close(); return r
def running(): return b'HLG_Lager.exe' in subprocess.run(['tasklist'],capture_output=True).stdout
def close():
    subprocess.run(['taskkill','/IM','HLG_Lager.exe'],capture_output=True); wait(lambda:not running(),30,'Programm schließt nicht')
def post(p,d): return get(p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s,*a,**k): super().__init__(*a,directory=str(WEB),**k)
    def log_message(s,*a): pass
threading.Thread(target=http.server.ThreadingHTTPServer(('127.0.0.1',9777),H).serve_forever,daemon=True).start()
def offer(v,exe):
    b=Path(exe).read_bytes(); (WEB/'neu.exe').write_bytes(b); (WEB/'version.json').write_text(json.dumps(dict(version=v,datei='neu.exe',sha256=hashlib.sha256(b).hexdigest())))
def setup(name,*a): ok(subprocess.run([str(R/'ausgabe'/name),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',*a],timeout=300).returncode==0,name+' installiert')
VER=json.loads((R/'ausgabe/version.json').read_text())['version']
offer(VER,R/'ausgabe/HLG_Lager_Update.exe')

setup('HLG_Lager_setup.exe'); ok(rows(DATA/'lager.db')==rows(SRC/'lager.db'),'Bestand identisch installiert')
subprocess.Popen([str(EXE)]); s=wait(lambda:(lambda x:x['enabled'] and x)(get('/api/update/status')),60,'Start'); ok(s['current']==VER and s['enabled'],'Programm läuft, Version '+VER)
items=get('/api/items'); ok(len(items)==488 and sum(i['quantity'] for i in items)==593,'488 Einträge, 593 Stück')
pics={i['image'] for i in items if i['image']}|{c['icon'] for c in get('/api/categories') if c['icon']}
c=sqlite3.connect(SRC/'lager.db'); pics|={r[0] for r in c.execute("select image from item_units where image<>''")}; c.close()
ok(all(get(p,True)==(SRC/p.lstrip('/')).read_bytes() for p in pics),f'{len(pics)} Bilder identisch')
for f in ('app.js','style.css','logo_hlg.jpg'): ok(get('/static/'+f,True)==(SRC/'static'/f).read_bytes(),f+' identisch')
get('/api/settings/theme',method='PUT',data=b'{"theme":"dark"}',headers={'Content-Type':'application/json'}); ok(b'data-theme="dark"' in get('/',True),'dunkle Ansicht gespeichert')
time.sleep(8); shot('1_programm'); s=get('/api/update/check',method='POST'); ok(s['available'] is None and s['check']=='ok','gleiche Version: Anzeige „aktuell“')
subprocess.run([str(EXE)],timeout=30); ok(get('/api/update/status')['current']==VER,'zweiter Start öffnet kein zweites Programm')
post('/api/categories',{'name':'TESTKAT'})
b=b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.png"\r\n\r\nBILD\r\n--x--\r\n'
up=get('/api/upload',data=b,headers={'Content-Type':'multipart/form-data; boundary=x'})['url']
j=json.loads((WEB/'version.json').read_text()); j.update(version='99.0.0',sha256='0'*64); (WEB/'version.json').write_text(json.dumps(j))
wait(lambda:get('/api/update/status')['available']=='99.0.0',30,'Update nicht erkannt'); ok(True,'neue Version im laufenden Programm erkannt')
get('/api/update/install',method='POST'); wait(lambda:get('/api/update/status')['status']=='error',60,'defekte Datei'); ok(running(),'beschädigtes Update wird abgelehnt, Programm läuft weiter')
offer('99.0.0',R/'build/test99/HLG_Lager_Update.exe'); time.sleep(32); shot('2_update_hinweis')
before=rows(DATA/'lager.db'); get('/api/update/install',method='POST')
wait(lambda:get('/api/update/status')['current']=='99.0.0',150,'Neustart nach Update'); ok(True,'Update installiert und Programm neu gestartet')
ok(rows(DATA/'lager.db')==before and any(k['name']=='TESTKAT' for k in get('/api/categories')),'Bestand nach Update unverändert')
ok(get(up,True)==b'BILD' and all(get(p,True) for p in pics),'alle Bilder nach Update da'); ok(len(list((DATA/'sicherungen').glob('*.db')))>=2,'Sicherung angelegt')
ok(b'data-theme="dark"' in get('/',True),'dunkle Ansicht nach Update erhalten')
time.sleep(8); shot('3_nach_update'); close()
un=EXE.parent/'unins000.exe'; subprocess.run([str(un),'/VERYSILENT','/SUPPRESSMSGBOXES'],timeout=120); time.sleep(5)
ok(not EXE.exists() and rows(DATA/'lager.db')==before,'Deinstallation lässt den Bestand stehen')
# Übernahme aus der bisherigen Browser-Version
DATA.rename(L/'HLG_Test_alt'); old=R/'build/alt'; shutil.copytree(R/'Lagerverwaltung_HLG',old/'Lagerverwaltung_HLG'); o=old/'Lagerverwaltung_HLG/backend/app'
c=sqlite3.connect(o/'lager.db'); c.execute("update items set name='GEÄNDERT' where id=1"); c.commit(); c.close(); (o/'static/uploads').mkdir(exist_ok=True); (o/'static/uploads/x.png').write_bytes(b'ALT')
setup('HLG_Lager_setup.exe','/ALTBESTAND='+str(old)); ok(rows(DATA/'lager.db')==rows(o/'lager.db'),'alter Bestand übernommen')
subprocess.Popen([str(EXE)]); wait(lambda:get('/api/update/status'),60,'Start 2'); ok(get('/api/items/1')['name']=='GEÄNDERT' and get('/static/uploads/x.png',True)==b'ALT','Änderungen und Bilder übernommen')
time.sleep(10); close()
# Echtes Update von der veröffentlichten Version 1.0.0
alt=R/'build/alt100.exe'
def laden(): alt.write_bytes(urllib.request.urlopen('https://raw.githubusercontent.com/JustFunLP/HLG_Lager_Updates/main/HLG_Lager_Update_1.0.0.exe',timeout=120).read()); return True
wait(laden,120,'Download 1.0.0')
ok(subprocess.run([str(alt),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART'],timeout=300).returncode==0,'1.0.0 installiert')
offer(VER,R/'ausgabe/HLG_Lager_Update.exe'); vor=rows(DATA/'lager.db'); subprocess.Popen([str(EXE)])
wait(lambda:get('/api/update/status')['available']==VER,60,'1.0.0 erkennt Update nicht'); time.sleep(8)
get('/api/update/install',method='POST'); wait(lambda:get('/api/update/status')['current']==VER,150,'Update von 1.0.0')
ok(rows(DATA/'lager.db')==vor,'Update von 1.0.0 auf '+VER+', Bestand unverändert'); time.sleep(10); shot('4_von_100'); close(); print('ALLES OK')
