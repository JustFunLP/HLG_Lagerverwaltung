"""Leitet die dunklen Farben aus style.css ab (style.css bleibt unverändert). Aufruf nach Änderungen an style.css."""
import colorsys, re
from pathlib import Path
S = Path(__file__).resolve().parents[1] / 'Lagerverwaltung_HLG/backend/app/static'
D = ':root[data-theme="dark"]'
KEEP = ('.sidebar', '.brand', 'nav', '.catnav', '.nav-label', '.cat-icon', '.modal{', '.filter-badge')
def rgb(h): h = h[1:]; h = ''.join(c*2 for c in h) if len(h) == 3 else h; return [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
def out(h, l, s): return '#%02x%02x%02x' % tuple(round(v*255) for v in colorsys.hls_to_rgb(h, l, s))
def conv(prop, val):
    val = val.replace('white', '#fff')
    def one(m):
        h, l, s = colorsys.rgb_to_hls(*rgb(m[0]))
        if prop == 'color': return m[0] if l > .97 else out(h, max(.72, 1-l*.75) if l < .4 else .68, min(s, .75))
        if l < .6: return '#6ea8da' if s > .3 and .5 < h < .7 else m[0]
        if prop.startswith('background'): return '#1e2124' if l > .995 else out(.58, .15+(1-l)*.9, .1)
        return out(.58, .24+(1-l)*.3, .08)
    val = re.sub(r'#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b', one, val)
    return val.replace('var(--red)', '#ee7c84') if prop == 'color' else val
css = re.sub(r'/\*.*?\*/', '', (S/'style.css').read_text(encoding='utf-8'), flags=re.S)
css = re.sub(r'@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}', '', css)
lines = [D+'{color-scheme:dark;--bg:#131517;--panel:#1e2124;--text:#e6e8ea;--muted:#9aa1a8;--line:#343a40}', D+' .sidebar{box-shadow:1px 0 0 #2d3236}']
for sel, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css):
    sel = sel.strip()
    if sel.startswith(':root') or any((sel+'{').startswith(k) for k in KEEP): continue
    white_text = re.search(r'(?<![-\w])color:(#fff|white)', body)
    ds = []
    for d in body.split(';'):
        if ':' not in d: continue
        p, v = [x.strip() for x in d.split(':', 1)]
        if p in ('color', 'background', 'background-color', 'box-shadow') or p.startswith('border'):
            n = v if white_text and p == 'background' else conv(p, v)
            if n != v: ds.append(f'{p}:{n}')
    if ds: lines.append(','.join(f'{D} {x.strip()}' for x in sel.split(',')) + '{' + ';'.join(ds) + '}')
(S/'dark.css').write_text('/* Erzeugt durch installer/dark_css.py */\n' + '\n'.join(lines) + '''
.icon-btn{width:38px;height:38px;display:grid;place-items:center;padding:0;border:1px solid var(--line);border-radius:4px;background:var(--panel);color:var(--muted);cursor:pointer;position:relative;flex:0 0 38px}
.icon-btn:hover{color:var(--text)}
.icon-btn svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.icon-btn .moon,.icon-btn .sun{grid-area:1/1}
.icon-btn .sun,:root[data-theme="dark"] .icon-btn .moon{display:none}
:root[data-theme="dark"] .icon-btn .sun{display:block}
#updateBtn svg{grid-area:1/1;display:none}
#updateBtn[data-state="unknown"] .u-unknown,#updateBtn[data-state="ok"] .u-ok,#updateBtn[data-state="new"] .u-new{display:block}
#updateBtn[data-state="ok"]{color:#2e8b57}
:root[data-theme="dark"] #updateBtn[data-state="ok"]{color:#5cc48c}
#updateBtn[data-state="new"]{color:#fff;background:var(--red);border-color:var(--red)}
''', encoding='utf-8')
