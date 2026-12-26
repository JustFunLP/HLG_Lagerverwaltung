"""Startprogramm der installierten Lagerverwaltung: eigenes Fenster statt Browser und Konsole."""
import ctypes, os, socket, sqlite3, sys, threading, time, urllib.request, webbrowser
from datetime import datetime
from pathlib import Path

NAME = 'HLG Lagerverwaltung'
DATA = Path(os.environ['LOCALAPPDATA']) / NAME
DATA.mkdir(parents=True, exist_ok=True)
os.environ['HLG_DATA_DIR'] = str(DATA)
LOG = DATA / 'protokoll.log'
if LOG.exists() and LOG.stat().st_size > 1_000_000: LOG.replace(DATA / 'protokoll_alt.log')
sys.stdout = sys.stderr = LOG.open('a', encoding='utf-8', buffering=1)

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Lagerverwaltung_HLG' / 'backend' / 'app'))
from version import VERSION

user32, kernel32 = ctypes.windll.user32, ctypes.WinDLL('kernel32', use_last_error=True)


def message(text, icon=0x40): user32.MessageBoxW(None, text, NAME, icon)


def already_running():
    global _mutex
    _mutex = kernel32.CreateMutexW(None, False, 'HLG_Lagerverwaltung_laeuft')
    if ctypes.get_last_error() != 183: return False
    h = user32.FindWindowW(None, f'{NAME} {VERSION}')
    if h:
        if user32.IsIconic(h): user32.ShowWindow(h, 9)
        user32.SetForegroundWindow(h)
    return True


def backup():
    """Vor dem ersten Start einer neuen Version die Datenbank sichern (die letzten 10 bleiben)."""
    db, mark, folder = DATA / 'lager.db', DATA / 'version.txt', DATA / 'sicherungen'
    old = mark.read_text(encoding='utf-8').strip() if mark.exists() else ''
    if db.exists() and old != VERSION:
        folder.mkdir(exist_ok=True)
        src = sqlite3.connect(db); dst = sqlite3.connect(folder / f'lager_{datetime.now():%Y-%m-%d_%H%M%S}_vor_{VERSION}.db')
        try: src.backup(dst)
        finally: src.close(); dst.close()
        for f in sorted(folder.glob('lager_*_vor_*.db'))[:-10]: f.unlink()
    mark.write_text(VERSION, encoding='utf-8')


def serve():
    import uvicorn, main
    sock = socket.socket(); sock.bind(('127.0.0.1', int(os.environ.get('HLG_PORT', '0'))))
    url = f'http://127.0.0.1:{sock.getsockname()[1]}'
    server = uvicorn.Server(uvicorn.Config(main.app, log_config=None, access_log=False))
    t = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True); t.start()
    for _ in range(150):
        try: urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=2).close(); return url, server, t
        except OSError:
            if not t.is_alive(): break
            time.sleep(.2)
    raise RuntimeError('Der lokale Dienst startet nicht.')


def open_window(url):
    import webview
    from webview.platforms import winforms
    if not winforms.is_chromium: return None
    from webview.platforms.edgechromium import EdgeChrome
    ready = EdgeChrome.on_webview_ready
    def on_ready(self, sender, args):  # Rechtsklick, Kopieren, Strg+F und F5 wie im Browser
        ready(self, sender, args)
        try:
            s = sender.CoreWebView2.Settings
            s.AreBrowserAcceleratorKeysEnabled = True; s.AreDefaultContextMenusEnabled = True
        except Exception as e: print('Fenstereinstellungen:', e)
    EdgeChrome.on_webview_ready = on_ready
    return webview, webview.create_window(f'{NAME} {VERSION}', url, width=1400, height=900, min_size=(900, 600),
                                          maximized=True, text_select=True, zoomable=True)


def run():
    if already_running(): return
    print(f'--- {datetime.now():%d.%m.%Y %H:%M:%S} Start {VERSION}')
    backup()
    url, server, thread = serve()
    import updater
    try: win = open_window(url)
    except Exception as e: print('Fenster:', e); win = None
    if win:
        webview, window = win
        updater.start(DATA, window.destroy)
        webview.start()
    else:  # ohne WebView2: normaler Browser wie bisher
        updater.start(DATA, lambda: os._exit(0))
        webbrowser.open(url)
        message('Die Lagerverwaltung läuft im Browser.\n\nZum Beenden hier auf OK klicken.')
    server.should_exit = True; thread.join(5)


if __name__ == '__main__':
    try: run()
    except Exception as e:
        import traceback; traceback.print_exc()
        message(f'Die Lagerverwaltung konnte nicht gestartet werden.\n\n{e}\n\nDetails: {LOG}', 0x10)
    sys.stdout.flush(); os._exit(0)
