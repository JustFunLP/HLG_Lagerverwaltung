"""Update-Funktion der installierten Lagerverwaltung.

Die Versionsinfo liegt im öffentlichen Repo HLG_Lager_Updates (nur Programm, kein Bestand).
Bei Start über start_windows.bat ist die Funktion ausgeschaltet.
"""
from __future__ import annotations
import hashlib, json, os, re, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path

try: from .version import VERSION
except ImportError: from version import VERSION

BASE_URL = os.environ.get('HLG_UPDATE_URL', 'https://raw.githubusercontent.com/JustFunLP/HLG_Lager_Updates/main/')
INTERVAL = int(os.environ.get('HLG_UPDATE_INTERVALL', '1800'))
MAX_SIZE = 200 * 1024 * 1024

state = {'enabled': False, 'current': VERSION, 'available': None, 'notes': '', 'status': 'idle', 'progress': 0, 'error': None, 'check': 'unknown'}
_info = None
_lock = threading.Lock()
_quit = None
_dir = None


def _tuple(v):
    if not re.fullmatch(r'\d{1,5}(\.\d{1,5}){1,3}', str(v)): raise ValueError('Ungültige Versionsnummer')
    p = [int(x) for x in str(v).split('.')]
    return tuple(p + [0] * (4 - len(p)))


def _open(name, timeout=20):
    req = urllib.request.Request(BASE_URL + name, headers={'User-Agent': f'HLG-Lagerverwaltung/{VERSION}', 'Cache-Control': 'no-cache'})
    for wait in (2, 5, 0):  # kurze Überlastung bei GitHub überbrücken
        try: return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code < 500 or not wait: raise
            time.sleep(wait)


def check():
    global _info
    with _open('version.json') as r: d = json.loads(r.read(65536).decode('utf-8-sig'))
    if _tuple(d['version']) <= _tuple(VERSION):
        if state['status'] == 'idle': _info = None; state['available'] = None
        return
    if not re.fullmatch(r'[A-Za-z0-9_.-]+\.exe', d['datei']) or not re.fullmatch(r'[0-9a-fA-F]{64}', d['sha256']):
        raise ValueError('Ungültige Versionsinfo')
    if state['status'] in ('idle', 'error'):
        _info = d; state.update(available=d['version'], notes=str(d.get('hinweis') or '')[:300])


def check_now():
    if state['enabled']:
        try: check(); state['check'] = 'ok'
        except Exception as e: print('Update-Pruefung nicht moeglich:', e, flush=True); state['check'] = 'failed'  # z. B. offline
    return state


def _loop():
    while True:
        check_now()
        time.sleep(INTERVAL)


def start(data_dir, on_quit):
    global _quit, _dir
    _quit, _dir = on_quit, Path(data_dir) / 'updates'
    _dir.mkdir(parents=True, exist_ok=True)
    for f in _dir.glob('*.exe'):
        try: f.unlink()
        except OSError: pass
    state['enabled'] = True
    threading.Thread(target=_loop, daemon=True).start()


def install():
    with _lock:
        if not state['enabled'] or not _info: return False
        if state['status'] in ('downloading', 'starting'): return True
        state.update(status='downloading', progress=0, error=None)
    threading.Thread(target=_install, args=(dict(_info),), daemon=True).start()
    return True


def _install(info):
    target = _dir / info['datei']
    try:
        h = hashlib.sha256(); done = 0
        with _open(info['datei'], 60) as r, target.open('wb') as f:
            total = int(r.headers.get('Content-Length') or 0)
            while chunk := r.read(262144):
                done += len(chunk)
                if done > MAX_SIZE: raise ValueError('Datei zu groß')
                h.update(chunk); f.write(chunk)
                if total: state['progress'] = min(100, done * 100 // total)
        if h.hexdigest().lower() != info['sha256'].lower(): raise ValueError('Die heruntergeladene Datei ist beschädigt.')
        state['status'] = 'starting'
        env = {k: v for k, v in os.environ.items() if not k.startswith('_PYI') and k != 'HLG_DATA_DIR'}
        env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
        if sys.platform == 'win32':
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        subprocess.Popen([str(target), '/SILENT', '/SP-', '/NORESTART', '/UPDATE=1'], env=env, cwd=str(_dir), close_fds=True)
        time.sleep(1.5)  # letzte Statusabfrage der Oberfläche noch beantworten
        _quit()
    except Exception as e:
        print('Update fehlgeschlagen:', e, flush=True)
        state.update(status='error', error='Das Update konnte nicht geladen werden. Bitte Internetverbindung prüfen und erneut versuchen.')
        try: target.unlink()
        except OSError: pass
