"""Shared, browser-local preferences for the professional workspaces."""
from pathlib import Path

PROFESSIONAL_PAGES = {
    '/studio':'professional.html',
    '/projects':'projects.html',
    '/editor':'editor.html',
    '/visualization':'visualization.html',
    '/ai-studio':'ai-studio.html',
    '/simulation-studio':'simulation-studio.html',
    '/resources-studio':'resources-studio.html',
    '/exports':'exports.html',
}

STYLE = """<style id="omega-preference-style">
:root{--omega-text:15px;--omega-code:13px;--omega-target:44px}
:root[data-omega-theme="light"]{color-scheme:light;--bg:#f3f5f8;--panel:#fff;--line:#b6c0cc;--edge:#b6c0cc;--ink:#182333;--muted:#44556a;--accent:#075f63;--warn:#9b3414;--focus:#075f63}
:root[data-omega-theme="contrast"]{color-scheme:dark;--bg:#000;--panel:#090909;--line:#b9c4d0;--edge:#b9c4d0;--ink:#fff;--muted:#e4eaf0;--accent:#a8fff3;--warn:#ffd29a;--focus:#fff}
:root[data-omega-size="large"]{--omega-text:17px;--omega-code:15px}
:root[data-omega-size="extra"]{--omega-text:19px;--omega-code:17px}
:root[data-omega-touch="large"]{--omega-target:52px}
body{font-size:var(--omega-text)}
main input,main button,main select,main textarea,.side a{min-height:var(--omega-target)}
main pre,main textarea{font-size:var(--omega-code)}
main table{font-size:calc(var(--omega-text) - 1px)}
:root[data-omega-theme="light"] .side a[aria-current]{background:#dcebec}
:root[data-omega-theme="light"] .legend span{background:#101319;padding:3px 8px;border-radius:4px}
:root[data-omega-theme="light"] #chart{background:#101319}
:root[data-omega-theme="light"] .barrow .track{background:#101319}
:root[data-omega-motion="reduced"] *, :root[data-omega-motion="reduced"] *::before, :root[data-omega-motion="reduced"] *::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
.omega-prefs{max-width:1400px;margin:12px auto 0;padding:0 24px;color:var(--ink)}
.omega-prefs details{border:1px solid var(--edge,var(--line));background:var(--panel);border-radius:8px;padding:8px 12px}
.omega-prefs summary{display:flex;align-items:center;min-height:var(--omega-target);cursor:pointer;font-weight:600;gap:8px}
.omega-prefs summary::before{content:"＋";font-size:1.1em;color:var(--accent)}
.omega-prefs details[open] summary::before{content:"−"}
.omega-prefs .omega-pref-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:12px;margin:12px 0}
.omega-prefs label{display:block;margin:0}
.omega-prefs select,.omega-prefs button{display:block;width:100%;font:inherit;color:inherit;background:var(--bg);border:1px solid var(--edge,var(--line));border-radius:6px;padding:8px;min-height:var(--omega-target)}
.omega-prefs p{color:var(--muted);margin:8px 0;overflow-wrap:anywhere}
.omega-prefs a{display:inline-flex;align-items:center;min-height:var(--omega-target);padding:4px 8px;color:var(--accent)}
.omega-prefs :focus-visible,.omega-skip:focus-visible{outline:2px solid var(--focus,var(--accent));outline-offset:3px}
.omega-skip{position:absolute;left:-9999px;top:4px;padding:12px;background:var(--panel);color:var(--ink);z-index:20}
.omega-skip:focus{left:8px}
@media(max-width:820px){.omega-prefs{padding:0 14px}}
</style>"""

PANEL = """<section class="omega-prefs" aria-label="Préférences du studio">
<details id="omega-pref-panel"><summary id="omega-pref-toggle" aria-keyshortcuts="Alt+Shift+P">Préférences d’affichage</summary>
<div class="omega-pref-grid">
<div><label for="omega-pref-theme">Thème</label><select id="omega-pref-theme"><option value="system">Système</option><option value="dark">Sombre</option><option value="light">Clair</option><option value="contrast">Contraste renforcé</option></select></div>
<div><label for="omega-pref-size">Taille du texte</label><select id="omega-pref-size"><option value="normal">Standard</option><option value="large">Grande</option><option value="extra">Très grande</option></select></div>
<div><label for="omega-pref-touch">Cibles tactiles</label><select id="omega-pref-touch"><option value="normal">Standard (44 px)</option><option value="large">Grandes (52 px)</option></select></div>
<div><label for="omega-pref-motion">Animations</label><select id="omega-pref-motion"><option value="system">Préférence système</option><option value="reduced">Réduites</option></select></div>
</div><button type="button" id="omega-pref-reset">Réinitialiser les préférences</button>
<p id="omega-pref-status" role="status" aria-live="polite"></p>
<p>Raccourci Alt + Maj + P : ouvrir ou fermer les préférences. Les réglages sont propres à ce navigateur et à l’adresse du serveur.</p>
<nav aria-label="Accès rapide aux espaces professionnels"><a href="/studio">Accueil</a><a href="/projects">Projets</a><a href="/editor">Éditeur</a><a href="/visualization">Résultats</a><a href="/ai-studio">IA</a><a href="/simulation-studio">COSMOS</a><a href="/resources-studio">ATLAS</a><a href="/exports">Exports</a></nav>
</details></section>
<script id="omega-preference-script">
(()=>{
'use strict';
const KEY='omega.professional.preferences.v1',root=document.documentElement,by=id=>document.getElementById(id);
const defaults={theme:'dark',size:'normal',touch:'normal',motion:'system'};
const allowed={theme:['system','dark','light','contrast'],size:['normal','large','extra'],touch:['normal','large'],motion:['system','reduced']};
let state={...defaults};
const dark=window.matchMedia('(prefers-color-scheme: dark)');
function validate(value){const out={...defaults};if(value&&typeof value==='object'&&!Array.isArray(value))for(const k of Object.keys(defaults))if(allowed[k].includes(value[k]))out[k]=value[k];return out}
function status(message){by('omega-pref-status').textContent=message}
function apply(){root.dataset.omegaTheme=state.theme==='system'?(dark.matches?'dark':'light'):state.theme;root.dataset.omegaSize=state.size;root.dataset.omegaTouch=state.touch;root.dataset.omegaMotion=state.motion;for(const k of Object.keys(defaults))by('omega-pref-'+k).value=state[k]}
function load(){try{const raw=localStorage.getItem(KEY);state=validate(raw===null?null:JSON.parse(raw));status('Préférences locales chargées.')}catch{state={...defaults};status('Stockage indisponible ou invalide : réglages par défaut pour cette page.')}apply()}
function save(){apply();try{localStorage.setItem(KEY,JSON.stringify(state));status('Préférences enregistrées dans ce navigateur.')}catch{status('Réglages appliqués pour cette page ; enregistrement indisponible.')}}
for(const k of Object.keys(defaults))by('omega-pref-'+k).addEventListener('change',()=>{state=validate({...state,[k]:by('omega-pref-'+k).value});save()});
by('omega-pref-reset').addEventListener('click',()=>{state={...defaults};save()});
window.addEventListener('storage',e=>{if(e.key===KEY||e.key===null)load()});
if(typeof dark.addEventListener==='function')dark.addEventListener('change',()=>{if(state.theme==='system')apply()});
document.addEventListener('keydown',e=>{if(e.defaultPrevented||e.repeat||e.isComposing||!e.altKey||!e.shiftKey||e.ctrlKey||e.metaKey||e.code!=='KeyP')return;const target=e.target;if(target instanceof Element&&target.closest('input,textarea,select,[contenteditable="true"]'))return;e.preventDefault();const panel=by('omega-pref-panel');panel.open=!panel.open;by('omega-pref-toggle').focus()});
load();
})();
</script>"""


def render_professional_page(studio, route):
    """Inject only static trusted assets; never interpolate requests or user data."""
    if not isinstance(route,str) or route not in PROFESSIONAL_PAGES:
        raise ValueError('unknown professional workspace')
    html = (Path(studio)/PROFESSIONAL_PAGES[route]).read_text(encoding='utf-8')
    if html.count('</head>')!=1 or html.count('<body>')!=1:
        raise ValueError('unexpected professional page template')
    if route=='/studio':
        if '<main id="main"' not in html:
            raise ValueError('missing studio main landmark')
        skip = ''
    else:
        if html.count('<main>')!=1:
            raise ValueError('missing workspace main landmark')
        html = html.replace('<main>','<main id="omega-main-content" tabindex="-1">',1)
        skip = '<a class="omega-skip" href="#omega-main-content">Aller au contenu</a>'
    return html.replace('</head>',STYLE+'</head>',1).replace('<body>','<body>'+skip+PANEL,1).encode('utf-8')
