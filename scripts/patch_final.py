from pathlib import Path

ROOT = Path("DARKSYS_MUSIC_Android")
if not ROOT.exists():
    ROOT = Path(".")
APP = ROOT / "app/src/main/python/app.py"
JAVA = ROOT / "app/src/main/java/com/darksys/music/MainActivity.java"
s = APP.read_text(encoding="utf-8")

# Request only AAC/M4A. Do not silently fall back to WebM/Opus.
s = s.replace("""        fmt = (
            'bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]'
            if quality == 'high'
            else 'bestaudio[ext=m4a][abr<=96]/bestaudio[ext=m4a]/bestaudio'
        )""", """        fmt = (
            'bestaudio[ext=m4a][acodec^=mp4a]'
            if quality == 'high'
            else 'bestaudio[ext=m4a][acodec^=mp4a][abr<=96]/bestaudio[ext=m4a][acodec^=mp4a]'
        )""")
s = s.replace("'extractor_args': {'youtube': {'player_client': ['android', 'ios']}},",
              "'extractor_args': {'youtube': {'player_client': ['ios']}},")
old_formats = """        if not url and info.get('formats'):
            audio_formats = [f for f in info['formats'] if f.get('url') and f.get('acodec') not in (None, 'none')]
            if audio_formats:
                audio_formats.sort(key=lambda f: (f.get('ext') == 'm4a', f.get('abr') or 0), reverse=True)
                url = audio_formats[0]['url']
                info['http_headers'] = audio_formats[0].get('http_headers') or info.get('http_headers') or {}"""
new_formats = """        if not url and info.get('formats'):
            audio_formats = [f for f in info['formats'] if f.get('url') and f.get('ext') == 'm4a' and str(f.get('acodec') or '').startswith('mp4a')]
            if audio_formats:
                audio_formats.sort(key=lambda f: f.get('abr') or 0, reverse=True)
                chosen = audio_formats[0]
                url = chosen['url']
                info['ext'] = chosen.get('ext')
                info['acodec'] = chosen.get('acodec')
                info['http_headers'] = chosen.get('http_headers') or info.get('http_headers') or {}"""
s = s.replace(old_formats, new_formats)
validate = """        if url:
            headers = dict(info.get('http_headers') or {})"""
validated = """        selected_ext = (info.get('ext') or '').lower()
        selected_codec = (info.get('acodec') or '').lower()
        if selected_ext != 'm4a' or not selected_codec.startswith('mp4a'):
            raise RuntimeError(f'Android uyumlu AAC/M4A akışı bulunamadı (ext={selected_ext}, acodec={selected_codec}).')
        if url:
            headers = dict(info.get('http_headers') or {})"""
s = s.replace(validate, validated, 1)
s = s.replace("response_headers.setdefault('Content-Type', 'audio/mp4')",
              "response_headers['Content-Type'] = 'audio/mp4'")
s = s.replace("return Response('YouTube ses bağlantısı alınamadı.', status=502)",
              "return Response('Desteklenen AAC/M4A ses akışı bulunamadı. Lütfen farklı bir parça deneyin.', status=415, headers={'Content-Type': 'text/plain; charset=utf-8'})")

responsive = r'''
/* Responsive touch layout: controls scale with the actual device viewport. */
:root{--ds-edge:clamp(12px,4vw,20px)}
.topbar{padding-left:var(--ds-edge);padding-right:var(--ds-edge)}
.fp-bar{padding:calc(env(safe-area-inset-top) + 8px) var(--ds-edge) 8px}
.fp-scroll{padding-left:clamp(14px,4.5vw,28px);padding-right:clamp(14px,4.5vw,28px);padding-bottom:calc(16px + env(safe-area-inset-bottom))}
.fp-aw{width:min(72vw,min(34vh,300px));height:min(72vw,min(34vh,300px));margin:clamp(10px,2.5vh,20px) auto clamp(12px,3vh,24px)}
.fp-ctrls{gap:clamp(2px,1.5vw,12px);margin-top:clamp(4px,1.5vh,10px);margin-bottom:clamp(10px,2.5vh,20px)}
.fpcb{font-size:clamp(1rem,5vw,1.4rem);padding:clamp(4px,1.7vw,9px);min-width:0;flex:1}
.fp-play{width:clamp(50px,16vw,64px)!important;height:clamp(50px,16vw,64px)!important;flex:0 0 auto}
.fp-extra{gap:clamp(2px,1.5vw,12px)}
.fp-ex-btn{min-width:0;flex:1;font-size:clamp(.85rem,4vw,1.05rem);padding:6px 2px}
.fp-ex-lb{font-size:clamp(.38rem,1.65vw,.52rem);letter-spacing:clamp(.2px,.25vw,1px);white-space:nowrap}
.ni{padding-left:clamp(2px,1vw,8px);padding-right:clamp(2px,1vw,8px)}
.ni-lb{font-size:clamp(.38rem,1.65vw,.5rem);letter-spacing:clamp(.2px,.25vw,1px)}
@media(max-height:680px){.fp-aw{width:min(58vw,25vh,240px);height:min(58vw,25vh,240px);margin:8px auto 10px}.fp-scroll{padding-bottom:calc(8px + env(safe-area-inset-bottom))}.fp-extra{margin-bottom:8px}}
@media(min-width:600px){.fp-scroll{max-width:520px;width:100%;margin:0 auto}.fp-bar{max-width:520px;width:100%;margin:0 auto}}
'''
if "/* Responsive touch layout: controls scale with the actual device viewport. */" not in s:
    s = s.replace("</style>", responsive + "\n</style>", 1)

if "window.handleAndroidBack = function()" not in s:
    s = s.replace("""function showPage(p) {
  document.querySelectorAll('.page').forEach(el=>el.classList.remove('active'));""",
    """let currentPage = 'home';
function showPage(p) {
  currentPage = p;
  document.querySelectorAll('.page').forEach(el=>el.classList.remove('active'));""")
    back_js = r'''
window.handleAndroidBack = function() {
  const isOpen = id => { const el=document.getElementById(id); return !!(el && el.classList.contains('open')); };
  if (isOpen('pl-modal')) { closeModal(); return true; }
  if (isOpen('bs-ov')) { closeBS(); return true; }
  for (const id of ['panel-queue','panel-artist','panel-pl']) {
    if (isOpen(id)) { closePanel(id); return true; }
  }
  const fp=document.getElementById('fp');
  if (fp && fp.classList.contains('open')) { closeFP(); return true; }
  if (currentPage && currentPage !== 'home') { showPage('home'); return true; }
  return false;
};
'''
    s = s.replace("function closePanel(id) { document.getElementById(id).classList.remove('open'); }",
                  "function closePanel(id) { document.getElementById(id).classList.remove('open'); }\n" + back_js)
APP.write_text(s, encoding="utf-8")

j = JAVA.read_text(encoding="utf-8")
old_back = """    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }"""
new_back = """    @Override
    public void onBackPressed() {
        if (webView == null) {
            super.onBackPressed();
            return;
        }
        webView.evaluateJavascript(
            "(function(){return window.handleAndroidBack ? window.handleAndroidBack() : false;})()",
            value -> {
                if (!"true".equals(value)) {
                    if (webView != null && webView.canGoBack()) webView.goBack();
                    else MainActivity.super.onBackPressed();
                }
            }
        );
    }"""
if old_back in j:
    j = j.replace(old_back, new_back)
JAVA.write_text(j, encoding="utf-8")
print("Applied AAC-only audio, responsive controls and Android back navigation.")
