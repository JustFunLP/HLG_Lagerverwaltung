from __future__ import annotations
import json, os, sqlite3, shutil, uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = Path(__file__).resolve().parent
# Installiertes Programm: Bestand und Bilder liegen getrennt vom Programm (HLG_DATA_DIR),
# damit Updates sie nie anfassen. Ohne die Variable gilt der Programmordner wie bisher.
DATA = Path(os.environ['HLG_DATA_DIR']) if os.environ.get('HLG_DATA_DIR') else BASE
DB = DATA / 'lager.db'
SEED = DATA / 'seed_data.json'
STATIC = BASE / 'static'
MEDIA = STATIC if DATA == BASE else DATA
UPLOADS = MEDIA / 'uploads'
UPLOADS.mkdir(parents=True, exist_ok=True)

app = FastAPI(title='HLG Lagerverwaltung')
if MEDIA != STATIC:
    for _n in ('uploads', 'imported_images', 'category_icons'):
        (MEDIA / _n).mkdir(parents=True, exist_ok=True)
        app.mount(f'/static/{_n}', StaticFiles(directory=MEDIA / _n), name=_n)
app.mount('/static', StaticFiles(directory=STATIC), name='static')


try: from . import updater
except ImportError: import updater

@app.get('/api/update/status')
def update_status(): return updater.state

@app.post('/api/update/check')
def update_check(): return updater.check_now()

SETTINGS = DATA / 'einstellungen.json'

def load_settings():
    try:
        d=json.loads(SETTINGS.read_text(encoding='utf-8')); return d if isinstance(d,dict) else {}
    except (OSError,ValueError): return {}

@app.put('/api/settings/theme')
def set_theme(payload: dict):
    theme=payload.get('theme')
    if theme not in ('light','dark'): raise HTTPException(400,'Unbekannte Darstellung')
    SETTINGS.write_text(json.dumps({**load_settings(),'theme':theme}),encoding='utf-8')
    return {'ok':True}

@app.post('/api/update/install')
def update_install():
    if not updater.install(): raise HTTPException(409,'Kein Update verfügbar')
    return {'ok':True}


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c


def init_db():
    c=conn()
    c.executescript('''
    CREATE TABLE IF NOT EXISTS categories(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT UNIQUE NOT NULL,
      sort_order INTEGER NOT NULL DEFAULT 0,
      icon TEXT
    );
    CREATE TABLE IF NOT EXISTS items(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      category TEXT NOT NULL,
      name TEXT NOT NULL,
      inventory_id TEXT,
      barcode TEXT,
      manufacturer TEXT,
      era TEXT,
      notes TEXT,
      quantity REAL NOT NULL DEFAULT 0,
      deployment_area TEXT,
      origin TEXT,
      received TEXT,
      registered TEXT,
      storage_location TEXT,
      image TEXT,
      extra_json TEXT NOT NULL DEFAULT '{}',
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS complete_sets(
      id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, set_type TEXT, inventory_id TEXT, barcode TEXT, era TEXT, storage_location TEXT, image TEXT, notes TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS complete_set_parts(
      id INTEGER PRIMARY KEY AUTOINCREMENT, set_id INTEGER NOT NULL, item_id INTEGER NOT NULL, unit_id INTEGER, created_at TEXT NOT NULL,
      UNIQUE(set_id,item_id,unit_id), FOREIGN KEY(set_id) REFERENCES complete_sets(id) ON DELETE CASCADE, FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE, FOREIGN KEY(unit_id) REFERENCES item_units(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS bookings(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      item_id INTEGER NOT NULL,
      booking_no TEXT UNIQUE NOT NULL,
      created_at TEXT NOT NULL,
      booking_type TEXT NOT NULL,
      amount REAL NOT NULL,
      quantity_before REAL NOT NULL,
      quantity_after REAL NOT NULL,
      partner TEXT,
      comment TEXT,
      FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE
    );
    ''')
    # Schema-Migration: Einzelstücke innerhalb eines zusammengefassten Gegenstands
    cat_cols={r['name'] for r in c.execute('PRAGMA table_info(categories)').fetchall()}
    if 'icon' not in cat_cols:
        c.execute("ALTER TABLE categories ADD COLUMN icon TEXT")
    default_icons={
      'Kopfbedeckungen':'/static/category_icons/kopfbedeckungen.png',
      'Atemschutzgeräte komplett':'/static/category_icons/atemschutzgeraete-komplett.jpeg',
      'Atemschutztechnik':'/static/category_icons/atemschutztechnik.png',
      'Ärmelabzeichen':'/static/category_icons/aermelabzeichen.png',
      'Komplettuniformen':'/static/category_icons/komplettuniformen.png',
      'Messtechnik':'/static/category_icons/messtechnik.png',
      'Funktechnik':'/static/category_icons/funktechnik.png',
      'Oberbekleidung':'/static/category_icons/oberbekleidung.jpeg',
      'Hosen':'/static/category_icons/hosen.jpeg',
      'Gürtel & Gurte':'/static/category_icons/guertel-gurte.png',
      'Schuhwerk':'/static/category_icons/schuhwerk.jpeg',
      'Technische Geräte':'/static/category_icons/technische-geraete.png'
    }
    for n,icon in default_icons.items():
        c.execute("UPDATE categories SET icon=COALESCE(NULLIF(icon,''),?) WHERE name=?",(icon,n))
    cols={r['name'] for r in c.execute('PRAGMA table_info(items)').fetchall()}
    if 'tracking_mode' not in cols:
        c.execute("ALTER TABLE items ADD COLUMN tracking_mode TEXT NOT NULL DEFAULT 'summary'")
    c.execute('''CREATE TABLE IF NOT EXISTS item_units(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      item_id INTEGER NOT NULL,
      unit_no INTEGER NOT NULL,
      inventory_id TEXT,
      barcode TEXT,
      manufacturer TEXT,
      era TEXT,
      deployment_area TEXT,
      origin TEXT,
      received TEXT,
      registered TEXT,
      storage_location TEXT,
      image TEXT,
      notes TEXT,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      UNIQUE(item_id, unit_no),
      FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE
    )''')
    unit_cols={r['name'] for r in c.execute('PRAGMA table_info(item_units)').fetchall()}
    for col in ('manufacturer','era','deployment_area','origin','received','registered','image'):
        if col not in unit_cols:
            c.execute(f"ALTER TABLE item_units ADD COLUMN {col} TEXT")
    count=c.execute('SELECT COUNT(*) n FROM items').fetchone()['n']
    if count==0 and SEED.exists():
        seed=json.loads(SEED.read_text(encoding='utf-8'))
        default_icons={
          'Kopfbedeckungen':'/static/category_icons/kopfbedeckungen.png','Atemschutzgeräte komplett':'/static/category_icons/atemschutzgeraete-komplett.jpeg',
          'Atemschutztechnik':'/static/category_icons/atemschutztechnik.png','Ärmelabzeichen':'/static/category_icons/aermelabzeichen.png',
          'Komplettuniformen':'/static/category_icons/komplettuniformen.png','Messtechnik':'/static/category_icons/messtechnik.png',
          'Funktechnik':'/static/category_icons/funktechnik.png','Oberbekleidung':'/static/category_icons/oberbekleidung.jpeg',
          'Hosen':'/static/category_icons/hosen.jpeg','Gürtel & Gurte':'/static/category_icons/guertel-gurte.png',
          'Schuhwerk':'/static/category_icons/schuhwerk.jpeg','Technische Geräte':'/static/category_icons/technische-geraete.png'}
        for idx,cat in enumerate(seed['categories']):
            c.execute('INSERT OR IGNORE INTO categories(name,sort_order,icon) VALUES (?,?,?)',(cat,idx,default_icons.get(cat)))
        now=datetime.now().isoformat(timespec='seconds')
        import re, collections
        groups=collections.defaultdict(list); ordinary=[]
        for x in seed['items']:
            extra=x.get('extra') or {}; mark=str(extra.get('Bestandskennzeichnung') or '').strip()
            m=re.fullmatch(r'(\d+)\s+von\s+(\d+)',mark,re.I)
            if m:
                key=(x.get('category'),x.get('name'),int(m.group(2)),x.get('origin'))
                groups[key].append((int(m.group(1)),x))
            else: ordinary.append(x)
        grouped=[]
        for key, rows in groups.items():
            total=key[2]; nums=sorted(n for n,_ in rows)
            if nums!=list(range(1,total+1)):
                ordinary.extend(x for _,x in rows); continue
            rows=sorted(rows,key=lambda z:z[0]); first=rows[0][1].copy()
            ex=dict(first.get('extra') or {}); ex.pop('Bestandskennzeichnung',None); first['extra']=ex
            first['quantity']=total; first['tracking_mode']='individual'
            # Elternfelder nur übernehmen, wenn sie bei allen Exemplaren identisch sind.
            for field in ('inventory_id','barcode','manufacturer','era','deployment_area','origin','received','registered','storage_location','image','notes'):
                vals=[r.get(field) for _,r in rows]
                if not all(v==vals[0] for v in vals): first[field]=None if field not in ('notes',) else first.get(field)
            first['_units']=[dict(unit_no=no,inventory_id=x.get('inventory_id'),barcode=x.get('barcode'),manufacturer=x.get('manufacturer'),era=x.get('era'),deployment_area=x.get('deployment_area'),origin=x.get('origin'),received=x.get('received'),registered=x.get('registered'),storage_location=x.get('storage_location'),image=x.get('image'),notes=x.get('notes')) for no,x in rows]
            grouped.append(first)
        for x in ordinary+grouped:
            mode=x.get('tracking_mode') or 'summary'
            cur=c.execute('''INSERT INTO items(category,name,inventory_id,barcode,manufacturer,era,notes,quantity,deployment_area,origin,received,registered,storage_location,image,extra_json,created_at,updated_at,tracking_mode)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(
                x.get('category'),x.get('name'),str(x.get('inventory_id')) if x.get('inventory_id') is not None else None,
                str(x.get('barcode')) if x.get('barcode') is not None else None,x.get('manufacturer'),x.get('era'),x.get('notes'),
                parse_qty(x.get('quantity')),x.get('deployment_area'),x.get('origin'),x.get('received'),x.get('registered'),x.get('storage_location'),x.get('image'),
                json.dumps(x.get('extra') or {},ensure_ascii=False),now,now,mode))
            iid=cur.lastrowid
            for u in x.get('_units') or []:
                c.execute('''INSERT INTO item_units(item_id,unit_no,inventory_id,barcode,manufacturer,era,deployment_area,origin,received,registered,storage_location,image,notes,created_at,updated_at)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(iid,u['unit_no'],u.get('inventory_id'),u.get('barcode'),u.get('manufacturer'),u.get('era'),u.get('deployment_area'),u.get('origin'),u.get('received'),u.get('registered'),u.get('storage_location'),u.get('image'),u.get('notes'),now,now))
        c.commit()
    # Bestehende Datensätze mit mehreren Stück werden standardmäßig als
    # aufklappbare Einzelstücke geführt. Vorhandene Einzelstücke bleiben kompakt.
    now=datetime.now().isoformat(timespec='seconds')
    for row in c.execute("SELECT id,quantity,inventory_id,barcode,storage_location FROM items WHERE tracking_mode='individual' AND quantity>1").fetchall():
        target=max(0,int(round(float(row['quantity'] or 0))))
        existing=c.execute('SELECT COUNT(*) n FROM item_units WHERE item_id=?',(row['id'],)).fetchone()['n']
        for no in range(existing+1,target+1):
            c.execute('INSERT OR IGNORE INTO item_units(item_id,unit_no,inventory_id,barcode,storage_location,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)',
                      (row['id'],no,None,None,row['storage_location'],None,now,now))
    c.commit()
    c.close()


def parse_qty(v):
    if v is None or v=='': return 0.0
    if isinstance(v,(int,float)): return float(v)
    s=str(v).strip().replace(',','.')
    # Excel-Kennzeichnungen wie '1 von 14' beschreiben ein konkretes
    # Einzelstueck innerhalb einer Serie und sind keine Zahl 114.
    import re
    if re.fullmatch(r'\d+\s+von(?:\s+\d+)?', s, flags=re.IGNORECASE):
        return 1.0
    try:
        return float(s)
    except:
        m=re.search(r'-?\d+(?:\.\d+)?', s)
        return float(m.group(0)) if m else 1.0


def row_item(r):
    d=dict(r)
    try: d['extra']=json.loads(d.pop('extra_json') or '{}')
    except: d['extra']={}; d.pop('extra_json',None)
    return d

init_db()

class ItemIn(BaseModel):
    category: str
    name: str
    inventory_id: Optional[str]=None
    barcode: Optional[str]=None
    manufacturer: Optional[str]=None
    era: Optional[str]=None
    notes: Optional[str]=None
    quantity: float=0
    deployment_area: Optional[str]=None
    origin: Optional[str]=None
    received: Optional[str]=None
    registered: Optional[str]=None
    storage_location: Optional[str]=None
    image: Optional[str]=None
    extra: dict={}
    tracking_mode: str='summary'

class BookingIn(BaseModel):
    item_id: int
    booking_type: str
    amount: float
    partner: Optional[str]=None
    comment: Optional[str]=None

class CategoryUpdate(BaseModel):
    name: str
    icon: Optional[str]=None

class CategoryDelete(BaseModel):
    reassign_to: Optional[str]=None

class BulkUpdate(BaseModel):
    item_ids: list[int]
    category: Optional[str]=None
    storage_location: Optional[str]=None

class UnitUpdate(BaseModel):
    inventory_id: Optional[str]=None
    barcode: Optional[str]=None
    manufacturer: Optional[str]=None
    era: Optional[str]=None
    deployment_area: Optional[str]=None
    origin: Optional[str]=None
    received: Optional[str]=None
    registered: Optional[str]=None
    storage_location: Optional[str]=None
    image: Optional[str]=None
    notes: Optional[str]=None

def sync_units(c, item_id:int, quantity:float, tracking_mode:str, parent_storage:Optional[str]=None):
    mode='individual' if tracking_mode=='individual' else 'summary'
    if mode!='individual':
        c.execute('DELETE FROM item_units WHERE item_id=?',(item_id,))
        return
    if abs(float(quantity)-round(float(quantity)))>1e-9:
        raise HTTPException(400,'Einzeln geführte Exemplare benötigen eine ganze Stückzahl.')
    target=max(0,int(round(float(quantity))))
    rows=c.execute('SELECT id,unit_no FROM item_units WHERE item_id=? ORDER BY unit_no',(item_id,)).fetchall()
    now=datetime.now().isoformat(timespec='seconds')
    if len(rows)<target:
        used={r['unit_no'] for r in rows}
        for no in range(1,target+1):
            if no not in used:
                c.execute('INSERT INTO item_units(item_id,unit_no,storage_location,created_at,updated_at) VALUES(?,?,?,?,?)',(item_id,no,parent_storage,now,now))
    elif len(rows)>target:
        remove=[r['id'] for r in rows[target:]]
        if remove:
            c.execute(f"DELETE FROM item_units WHERE id IN ({','.join('?'*len(remove))})",remove)

@app.get('/')
def root():
    html=(STATIC/'index.html').read_text(encoding='utf-8')
    if load_settings().get('theme')=='dark': html=html.replace('<html lang="de">','<html lang="de" data-theme="dark">',1)
    return HTMLResponse(html,headers={'Cache-Control':'no-store'})

@app.get('/api/categories')
def categories():
    c=conn(); rows=c.execute('SELECT c.id, c.name, c.sort_order, c.icon, COALESCE(SUM(i.quantity),0) item_count, COALESCE(SUM(i.quantity),0) total_quantity FROM categories c LEFT JOIN items i ON i.category=c.name GROUP BY c.id ORDER BY c.sort_order,c.name').fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/categories')
def add_category(payload: dict):
    name=(payload.get('name') or '').strip()
    icon=(payload.get('icon') or '').strip() or None
    if not name: raise HTTPException(400,'Kategoriename fehlt')
    c=conn(); mx=c.execute('SELECT COALESCE(MAX(sort_order),-1)+1 n FROM categories').fetchone()['n']
    try: c.execute('INSERT INTO categories(name,sort_order,icon) VALUES(?,?,?)',(name,mx,icon)); c.commit()
    except sqlite3.IntegrityError: raise HTTPException(409,'Kategorie existiert bereits')
    finally: c.close()
    return {'ok':True}

@app.put('/api/categories/{category_id}')
def update_category(category_id:int, payload:CategoryUpdate):
    name=payload.name.strip()
    if not name: raise HTTPException(400,'Kategoriename fehlt')
    c=conn()
    old=c.execute('SELECT name FROM categories WHERE id=?',(category_id,)).fetchone()
    if not old:
        c.close(); raise HTTPException(404,'Kategorie nicht gefunden')
    try:
        c.execute('UPDATE categories SET name=?,icon=? WHERE id=?',(name,payload.icon,category_id))
        c.execute('UPDATE items SET category=? WHERE category=?',(name,old['name']))
        c.commit()
    except sqlite3.IntegrityError:
        c.rollback(); c.close(); raise HTTPException(409,'Kategorie existiert bereits')
    c.close(); return {'ok':True}

@app.delete('/api/categories/{category_id}')
def delete_category(category_id:int, payload:CategoryDelete):
    c=conn()
    cat=c.execute('SELECT name FROM categories WHERE id=?',(category_id,)).fetchone()
    if not cat:
        c.close(); raise HTTPException(404,'Kategorie nicht gefunden')
    count=c.execute('SELECT COUNT(*) n FROM items WHERE category=?',(cat['name'],)).fetchone()['n']
    target=(payload.reassign_to or '').strip()
    if count:
        if not target:
            c.close(); raise HTTPException(400,'Kategorie enthält Gegenstände. Zielkategorie zum Umziehen auswählen.')
        if target==cat['name']:
            c.close(); raise HTTPException(400,'Zielkategorie muss eine andere Kategorie sein.')
        if not c.execute('SELECT 1 FROM categories WHERE name=?',(target,)).fetchone():
            c.close(); raise HTTPException(400,'Zielkategorie existiert nicht.')
        c.execute('UPDATE items SET category=? WHERE category=?',(target,cat['name']))
    c.execute('DELETE FROM categories WHERE id=?',(category_id,))
    c.commit(); c.close(); return {'ok':True,'moved_items':count,'target':target or None}

@app.get('/api/items')
def list_items(category: Optional[str]=None, q: Optional[str]=None, limit:int=2000):
    sql='SELECT items.*, (SELECT COUNT(*) FROM item_units u WHERE u.item_id=items.id) AS unit_count FROM items WHERE 1=1'; args=[]
    if category: sql+=' AND category=?'; args.append(category)
    if q:
        term=f'%{q}%'; sql+=' AND (name LIKE ? OR notes LIKE ? OR manufacturer LIKE ? OR storage_location LIKE ? OR origin LIKE ? OR barcode LIKE ? OR inventory_id LIKE ?)'; args += [term]*7
    sql+=' ORDER BY category,name LIMIT ?'; args.append(min(max(limit,1),5000))
    c=conn(); rows=c.execute(sql,args).fetchall()
    # Suchwerte der Einzelstücke mitliefern, damit z. B. deren Barcodes gefunden werden.
    unit_values={}
    for u in c.execute('SELECT item_id,notes,inventory_id,barcode,manufacturer,deployment_area,origin,storage_location,era FROM item_units'):
        unit_values.setdefault(u['item_id'],[]).extend(v for v in tuple(u)[1:] if v)
    c.close(); out=[row_item(r) for r in rows]
    for d in out: d['unit_search']=unit_values.get(d['id'],[])
    return out

@app.get('/api/items/{item_id}')
def get_item(item_id:int):
    c=conn(); r=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
    if not r: c.close(); raise HTTPException(404,'Nicht gefunden')
    bookings=c.execute('SELECT * FROM bookings WHERE item_id=? ORDER BY id DESC LIMIT 100',(item_id,)).fetchall()
    units=c.execute('SELECT * FROM item_units WHERE item_id=? ORDER BY unit_no',(item_id,)).fetchall()
    memberships=c.execute('SELECT DISTINCT s.id,s.name,s.storage_location,p.unit_id FROM complete_set_parts p JOIN complete_sets s ON s.id=p.set_id WHERE p.item_id=? ORDER BY s.name',(item_id,)).fetchall(); c.close()
    d=row_item(r); d['bookings']=[dict(x) for x in bookings]; d['units']=[dict(x) for x in units]; d['complete_sets']=[dict(x) for x in memberships]; return d

@app.post('/api/items')
def create_item(x:ItemIn):
    c=conn(); now=datetime.now().isoformat(timespec='seconds')
    if not c.execute('SELECT 1 FROM categories WHERE name=?',(x.category,)).fetchone():
        mx=c.execute('SELECT COALESCE(MAX(sort_order),-1)+1 n FROM categories').fetchone()['n']; c.execute('INSERT INTO categories(name,sort_order) VALUES(?,?)',(x.category,mx))
    mode='individual' if x.tracking_mode=='individual' else 'summary'
    cur=c.execute('''INSERT INTO items(category,name,inventory_id,barcode,manufacturer,era,notes,quantity,deployment_area,origin,received,registered,storage_location,image,extra_json,created_at,updated_at,tracking_mode)
    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(x.category,x.name,x.inventory_id,x.barcode,x.manufacturer,x.era,x.notes,x.quantity,x.deployment_area,x.origin,x.received,x.registered,x.storage_location,x.image,json.dumps(x.extra,ensure_ascii=False),now,now,mode))
    iid=cur.lastrowid
    sync_units(c,iid,x.quantity,mode,x.storage_location)
    c.commit(); c.close(); return {'id':iid}

@app.put('/api/items/{item_id}')
def update_item(item_id:int,x:ItemIn):
    c=conn(); now_dt=datetime.now(); now=now_dt.isoformat(timespec='seconds')
    before=c.execute('SELECT quantity FROM items WHERE id=?',(item_id,)).fetchone()
    if not before:
        c.close(); raise HTTPException(404,'Nicht gefunden')
    if not c.execute('SELECT 1 FROM categories WHERE name=?',(x.category,)).fetchone():
        mx=c.execute('SELECT COALESCE(MAX(sort_order),-1)+1 n FROM categories').fetchone()['n']
        c.execute('INSERT INTO categories(name,sort_order) VALUES(?,?)',(x.category,mx))
    old_qty=float(before['quantity'] or 0)
    mode='individual' if x.tracking_mode=='individual' else 'summary'
    cur=c.execute('''UPDATE items SET category=?,name=?,inventory_id=?,barcode=?,manufacturer=?,era=?,notes=?,quantity=?,deployment_area=?,origin=?,received=?,registered=?,storage_location=?,image=?,extra_json=?,updated_at=?,tracking_mode=? WHERE id=?''',
    (x.category,x.name,x.inventory_id,x.barcode,x.manufacturer,x.era,x.notes,x.quantity,x.deployment_area,x.origin,x.received,x.registered,x.storage_location,x.image,json.dumps(x.extra,ensure_ascii=False),now,mode,item_id))
    sync_units(c,item_id,x.quantity,mode,x.storage_location)
    if float(x.quantity)!=old_qty:
        no=now_dt.strftime('B%Y%m%d%H%M%S%f')[:-3]
        c.execute('''INSERT INTO bookings(item_id,booking_no,created_at,booking_type,amount,quantity_before,quantity_after,partner,comment) VALUES(?,?,?,?,?,?,?,?,?)''',
                  (item_id,no,now,'Bearbeiten',abs(float(x.quantity)-old_qty),old_qty,float(x.quantity),None,'Anzahl über Gegenstand bearbeiten geändert'))
    c.commit(); c.close(); return {'ok':True}

@app.delete('/api/items/{item_id}')
def delete_item(item_id:int):
    c=conn(); r=c.execute('SELECT image FROM items WHERE id=?',(item_id,)).fetchone()
    if not r: c.close(); raise HTTPException(404,'Nicht gefunden')
    c.execute('DELETE FROM items WHERE id=?',(item_id,)); c.commit(); c.close(); return {'ok':True}

@app.get('/api/items/{item_id}/units')
def list_units(item_id:int):
    c=conn(); rows=c.execute('SELECT * FROM item_units WHERE item_id=? ORDER BY unit_no',(item_id,)).fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/items/{item_id}/units')
def add_unit(item_id:int, x:UnitUpdate):
    c=conn(); parent=c.execute('SELECT id,tracking_mode FROM items WHERE id=?',(item_id,)).fetchone()
    if not parent:
        c.close(); raise HTTPException(404,'Gruppe nicht gefunden')
    if parent['tracking_mode']!='individual':
        c.close(); raise HTTPException(400,'Gegenstand ist keine Gruppe')
    no=c.execute('SELECT COALESCE(MAX(unit_no),0)+1 n FROM item_units WHERE item_id=?',(item_id,)).fetchone()['n']
    now=datetime.now().isoformat(timespec='seconds')
    cur=c.execute("""INSERT INTO item_units(item_id,unit_no,inventory_id,barcode,manufacturer,era,deployment_area,origin,received,registered,storage_location,image,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(item_id,no,x.inventory_id,x.barcode,x.manufacturer,x.era,x.deployment_area,x.origin,x.received,x.registered,x.storage_location,x.image,x.notes,now,now))
    count=c.execute('SELECT COUNT(*) n FROM item_units WHERE item_id=?',(item_id,)).fetchone()['n']
    c.execute('UPDATE items SET quantity=?,updated_at=? WHERE id=?',(count,now,item_id)); c.commit(); iid=cur.lastrowid; c.close()
    return {'id':iid,'unit_no':no}

@app.delete('/api/items/{item_id}/units/{unit_id}')
def delete_unit(item_id:int,unit_id:int):
    c=conn(); r=c.execute('SELECT id FROM item_units WHERE id=? AND item_id=?',(unit_id,item_id)).fetchone()
    if not r:
        c.close(); raise HTTPException(404,'Gegenstand nicht gefunden')
    c.execute('DELETE FROM item_units WHERE id=?',(unit_id,))
    rows=c.execute('SELECT id FROM item_units WHERE item_id=? ORDER BY unit_no,id',(item_id,)).fetchall()
    for no,row in enumerate(rows,1): c.execute('UPDATE item_units SET unit_no=? WHERE id=?',(no,row['id']))
    now=datetime.now().isoformat(timespec='seconds'); c.execute('UPDATE items SET quantity=?,updated_at=? WHERE id=?',(len(rows),now,item_id)); c.commit(); c.close()
    return {'ok':True,'quantity':len(rows)}

@app.put('/api/items/{item_id}/units/{unit_id}')
def update_unit(item_id:int,unit_id:int,x:UnitUpdate):
    c=conn(); r=c.execute('SELECT id FROM item_units WHERE id=? AND item_id=?',(unit_id,item_id)).fetchone()
    if not r:
        c.close(); raise HTTPException(404,'Einzelstück nicht gefunden')
    c.execute('''UPDATE item_units SET inventory_id=?,barcode=?,manufacturer=?,era=?,deployment_area=?,origin=?,received=?,registered=?,storage_location=?,image=?,notes=?,updated_at=? WHERE id=?''',
              (x.inventory_id,x.barcode,x.manufacturer,x.era,x.deployment_area,x.origin,x.received,x.registered,x.storage_location,x.image,x.notes,datetime.now().isoformat(timespec='seconds'),unit_id))
    c.commit(); c.close(); return {'ok':True}

@app.post('/api/upload')
async def upload(file:UploadFile=File(...)):
    ext=Path(file.filename or '').suffix.lower()
    if ext not in ('.png','.jpg','.jpeg','.webp'): raise HTTPException(400,'Nur PNG/JPG/WEBP')
    name=f'{uuid.uuid4().hex}{ext}'; dest=UPLOADS/name
    with dest.open('wb') as f: shutil.copyfileobj(file.file,f)
    return {'url':f'/static/uploads/{name}'}

@app.get('/api/bookings')
def bookings(limit:int=500):
    c=conn(); rows=c.execute('''SELECT b.*,i.name item_name,i.category FROM bookings b JOIN items i ON i.id=b.item_id ORDER BY b.id DESC LIMIT ?''',(min(limit,2000),)).fetchall(); c.close(); return [dict(r) for r in rows]

@app.post('/api/bookings')
def make_booking(x:BookingIn):
    if x.amount < 0: raise HTTPException(400,'Menge darf nicht negativ sein')
    c=conn(); item=c.execute('SELECT * FROM items WHERE id=?',(x.item_id,)).fetchone()
    if not item: c.close(); raise HTTPException(404,'Artikel nicht gefunden')
    before=float(item['quantity'] or 0); typ=x.booking_type
    if typ in ('Zugang','Korrektur +'): after=before+x.amount
    elif typ in ('Abgang','Korrektur -'):
        after=before-x.amount
        if after<0: c.close(); raise HTTPException(400,'Abgang würde zu negativem Bestand führen')
    elif typ=='Inventur': after=x.amount
    else: c.close(); raise HTTPException(400,'Unbekannte Buchungsart')
    now=datetime.now(); no=now.strftime('B%Y%m%d%H%M%S%f')[:-3]
    c.execute('UPDATE items SET quantity=?,updated_at=? WHERE id=?',(after,now.isoformat(timespec='seconds'),x.item_id))
    c.execute('''INSERT INTO bookings(item_id,booking_no,created_at,booking_type,amount,quantity_before,quantity_after,partner,comment) VALUES(?,?,?,?,?,?,?,?,?)''',
              (x.item_id,no,now.isoformat(timespec='seconds'),typ,x.amount,before,after,x.partner,x.comment))
    c.commit(); c.close(); return {'ok':True,'booking_no':no,'quantity_after':after}

@app.post('/api/bulk/items')
def bulk_update(x:BulkUpdate):
    ids=sorted(set(int(i) for i in x.item_ids if int(i)>0))
    if not ids: raise HTTPException(400,'Keine Gegenstände ausgewählt')
    if x.category is None and x.storage_location is None:
        raise HTTPException(400,'Keine Änderung ausgewählt')
    c=conn()
    if x.category is not None:
        cat=x.category.strip()
        if not cat: c.close(); raise HTTPException(400,'Kategorie darf nicht leer sein')
        if not c.execute('SELECT 1 FROM categories WHERE name=?',(cat,)).fetchone():
            c.close(); raise HTTPException(400,'Kategorie existiert nicht')
    placeholders=','.join('?'*len(ids))
    sets=[]; args=[]
    if x.category is not None: sets.append('category=?'); args.append(x.category.strip())
    if x.storage_location is not None: sets.append('storage_location=?'); args.append(x.storage_location.strip() or None)
    now=datetime.now().isoformat(timespec='seconds')
    sets.append('updated_at=?'); args.append(now)
    args.extend(ids)
    cur=c.execute(f"UPDATE items SET {', '.join(sets)} WHERE id IN ({placeholders})",args)
    # Die Einzelstücke einer Gruppe ziehen beim Umlagern mit um.
    if x.storage_location is not None:
        c.execute(f"UPDATE item_units SET storage_location=?,updated_at=? WHERE item_id IN ({placeholders})",[x.storage_location.strip() or None,now,*ids])
    c.commit(); c.close(); return {'ok':True,'updated':cur.rowcount}

class CompleteSetIn(BaseModel):
    name: str
    set_type: Optional[str]=None
    inventory_id: Optional[str]=None
    barcode: Optional[str]=None
    era: Optional[str]=None
    storage_location: Optional[str]=None
    image: Optional[str]=None
    notes: Optional[str]=None

class CompleteSetPartIn(BaseModel):
    item_id: int
    unit_id: Optional[int]=None

@app.get('/api/complete-sets')
def list_complete_sets():
    c=conn(); rows=c.execute('SELECT s.*,COUNT(p.id) part_count FROM complete_sets s LEFT JOIN complete_set_parts p ON p.set_id=s.id GROUP BY s.id ORDER BY s.name').fetchall(); c.close(); return [dict(r) for r in rows]

@app.post('/api/complete-sets')
def create_complete_set(x:CompleteSetIn):
    c=conn(); now=datetime.now().isoformat(timespec='seconds'); cur=c.execute('INSERT INTO complete_sets(name,set_type,inventory_id,barcode,era,storage_location,image,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(x.name,x.set_type,x.inventory_id,x.barcode,x.era,x.storage_location,x.image,x.notes,now,now)); c.commit(); sid=cur.lastrowid; c.close(); return {'id':sid}

@app.get('/api/complete-sets/{set_id}')
def get_complete_set(set_id:int):
    c=conn(); st=c.execute('SELECT * FROM complete_sets WHERE id=?',(set_id,)).fetchone()
    if not st: c.close(); raise HTTPException(404,'Komplettset nicht gefunden')
    parts=c.execute('SELECT p.id part_id,p.item_id,p.unit_id,i.name,i.category,i.image item_image,u.unit_no,u.image unit_image,u.inventory_id unit_inventory,u.barcode unit_barcode FROM complete_set_parts p JOIN items i ON i.id=p.item_id LEFT JOIN item_units u ON u.id=p.unit_id WHERE p.set_id=? ORDER BY i.category,i.name,u.unit_no',(set_id,)).fetchall(); c.close(); d=dict(st); d['parts']=[dict(r) for r in parts]; return d

@app.put('/api/complete-sets/{set_id}')
def update_complete_set(set_id:int,x:CompleteSetIn):
    c=conn(); now=datetime.now().isoformat(timespec='seconds'); cur=c.execute('UPDATE complete_sets SET name=?,set_type=?,inventory_id=?,barcode=?,era=?,storage_location=?,image=?,notes=?,updated_at=? WHERE id=?',(x.name,x.set_type,x.inventory_id,x.barcode,x.era,x.storage_location,x.image,x.notes,now,set_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Komplettset nicht gefunden')
    return {'ok':True}

@app.delete('/api/complete-sets/{set_id}')
def delete_complete_set(set_id:int):
    c=conn(); c.execute('DELETE FROM complete_sets WHERE id=?',(set_id,)); c.commit(); c.close(); return {'ok':True}

@app.get('/api/complete-set-candidates')
def complete_set_candidates(q:Optional[str]=None, set_id:Optional[int]=None):
    c=conn(); rows=c.execute('SELECT * FROM items ORDER BY category,name').fetchall(); out=[]; term=(q or '').lower().strip()
    for r in rows:
        units=c.execute('SELECT * FROM item_units WHERE item_id=? ORDER BY unit_no',(r['id'],)).fetchall()
        candidates=[]
        if units:
            for u in units:
                candidates.append({
                    'item_id':r['id'],'unit_id':u['id'],'unit_no':u['unit_no'],
                    'name':f"{r['name']} – Exemplar {u['unit_no']}",'base_name':r['name'],'category':r['category'],
                    'inventory_id':u['inventory_id'],'barcode':u['barcode'],'storage_location':u['storage_location'] or r['storage_location'],
                    'manufacturer':u['manufacturer'] or r['manufacturer'],'era':u['era'] or r['era'],'image':u['image'] or r['image']
                })
        else:
            candidates.append({
                'item_id':r['id'],'unit_id':None,'unit_no':None,'name':r['name'],'base_name':r['name'],'category':r['category'],
                'inventory_id':r['inventory_id'],'barcode':r['barcode'],'storage_location':r['storage_location'],
                'manufacturer':r['manufacturer'],'era':r['era'],'image':r['image']
            })
        for d in candidates:
            memberships=c.execute("SELECT s.id,s.name FROM complete_set_parts p JOIN complete_sets s ON s.id=p.set_id WHERE p.item_id=? AND ((p.unit_id IS NULL AND ? IS NULL) OR p.unit_id=?) ORDER BY s.name",(d['item_id'],d['unit_id'],d['unit_id'])).fetchall()
            d['complete_sets']=[dict(x) for x in memberships]
            d['in_current_set']=bool(set_id and any(x['id']==set_id for x in memberships))
            hay=' '.join(str(v or '') for v in (d['name'],d['category'],d['inventory_id'],d['barcode'],d['storage_location'],d['manufacturer'],d['era'])).lower()
            if not term or term in hay: out.append(d)
    c.close(); return out

@app.post('/api/complete-sets/{set_id}/parts')
def add_complete_set_part(set_id:int,x:CompleteSetPartIn):
    c=conn()
    if not c.execute('SELECT 1 FROM complete_sets WHERE id=?',(set_id,)).fetchone(): c.close(); raise HTTPException(404,'Komplettset nicht gefunden')
    if not c.execute('SELECT 1 FROM items WHERE id=?',(x.item_id,)).fetchone(): c.close(); raise HTTPException(404,'Gegenstand nicht gefunden')
    if x.unit_id and not c.execute('SELECT 1 FROM item_units WHERE id=? AND item_id=?',(x.unit_id,x.item_id)).fetchone(): c.close(); raise HTTPException(400,'Exemplar gehört nicht zum Gegenstand')
    try: c.execute('INSERT INTO complete_set_parts(set_id,item_id,unit_id,created_at) VALUES(?,?,?,?)',(set_id,x.item_id,x.unit_id,datetime.now().isoformat(timespec='seconds'))); c.commit()
    except sqlite3.IntegrityError: c.close(); raise HTTPException(409,'Dieser Bestandteil ist bereits im Komplettset')
    c.close(); return {'ok':True}

@app.delete('/api/complete-sets/{set_id}/parts/{part_id}')
def delete_complete_set_part(set_id:int,part_id:int):
    c=conn(); c.execute('DELETE FROM complete_set_parts WHERE id=? AND set_id=?',(part_id,set_id)); c.commit(); c.close(); return {'ok':True}

@app.get('/api/dashboard')
def dashboard():
    c=conn()
    stats={}
    stats['items']=c.execute('SELECT COALESCE(SUM(quantity),0) n FROM items').fetchone()['n']
    stats['quantity']=c.execute('SELECT COALESCE(SUM(quantity),0) n FROM items').fetchone()['n']
    stats['categories']=c.execute('SELECT COUNT(*) n FROM categories').fetchone()['n']
    stats['with_images']=c.execute("SELECT COUNT(*) n FROM items WHERE image IS NOT NULL AND image<>''").fetchone()['n']
    stats['locations']=c.execute("SELECT COUNT(DISTINCT storage_location) n FROM items WHERE storage_location IS NOT NULL AND storage_location<>''").fetchone()['n']
    stats['by_category']=[dict(r) for r in c.execute('SELECT category,COALESCE(SUM(quantity),0) item_count,COALESCE(SUM(quantity),0) quantity FROM items GROUP BY category ORDER BY item_count DESC')]
    stats['recent']=[dict(r) for r in c.execute('''SELECT b.*,i.name item_name FROM bookings b JOIN items i ON i.id=b.item_id ORDER BY b.id DESC LIMIT 8''')]
    c.close(); return stats
