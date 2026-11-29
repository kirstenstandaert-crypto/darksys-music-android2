from pathlib import Path

root = Path("DARKSYS_MUSIC_Android")
if not root.exists():
    root = Path(".")
p = root / "app/src/main/python/app.py"
if not p.exists():
    raise SystemExit(f"app.py bulunamadı: {p.resolve()}")
s = p.read_text(encoding="utf-8")

old_logo = '<div class="topbar-logo"><svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="29" fill="#06303A" stroke="#00D9F5" stroke-width="2"/><path d="M15 13h16c13 0 22 7 22 19S44 51 31 51H15z M24 22v20h7c8 0 13-4 13-10s-5-10-13-10z" fill="#00F5D4" fill-rule="evenodd"/><path d="m30 24 14 8-14 8z" fill="#fff"/><path d="M5 29h5v6H5zm49 0h5v6h-5z" fill="#00D9F5"/></svg><span>DARKSYS</span></div>'
s = s.replace(old_logo, '<div class="topbar-logo">DARKSYS</div>')

needle = '      <div class="set-grp">\n        <div class="set-grp-ttl">UYGULAMA VE VERİ YÖNETİMİ</div>'
panel = """      <div class="set-grp">
        <div class="set-grp-ttl">HATA KAYITLARI</div>
        <div class="set-row">
          <div class="set-info"><div class="set-lbl">Oynatma hata kayıtları</div><div class="set-sub">Son 60 olay bu cihazda saklanır.</div></div>
          <button class="set-act" onclick="refreshDiag()">Yenile</button>
        </div>
        <div style="padding:0 16px 12px">
          <pre id="diag-log" style="white-space:pre-wrap;overflow-wrap:anywhere;max-height:220px;overflow:auto;font-size:11px;color:var(--muted);background:var(--card);padding:10px;border-radius:10px">Henüz kayıt yok.</pre>
          <div style="display:flex;gap:8px">
            <button class="set-act" onclick="copyDiag()">Kayıtları Kopyala</button>
            <button class="set-act danger" onclick="clearDiag()">Temizle</button>
          </div>
        </div>
      </div>
"""
if 'id="diag-log"' not in s:
    if needle not in s:
        raise SystemExit("Ayarlar bölümünün yerleştirme noktası bulunamadı.")
    s = s.replace(needle, panel + needle, 1)

marker = 'function playSong(i, nocache = false) {'
js = r"""
const DIAG_KEY = 'ds_diag_logs';
function diagLog(stage, detail='') {
  try {
    const rows = JSON.parse(localStorage.getItem(DIAG_KEY) || '[]');
    rows.unshift({time:new Date().toLocaleString(), stage, detail:String(detail).slice(0,500), song:Q[idx]?.title || ''});
    localStorage.setItem(DIAG_KEY, JSON.stringify(rows.slice(0,60)));
  } catch(e) {}
}
function refreshDiag() {
  const rows=JSON.parse(localStorage.getItem(DIAG_KEY)||'[]');
  const el=document.getElementById('diag-log');
  if(el) el.textContent=rows.length ? rows.map(x=> '['+x.time+'] '+x.stage+(x.song?' | '+x.song:'')+(x.detail?' | '+x.detail:'')).join('\n') : 'Henüz kayıt yok.';
}
function copyDiag() {
  const rows=JSON.parse(localStorage.getItem(DIAG_KEY)||'[]');
  const txt=rows.map(x=> '['+x.time+'] '+x.stage+' | '+x.song+' | '+x.detail).join('\n') || 'Kayıt yok';
  if(navigator.clipboard?.writeText) navigator.clipboard.writeText(txt).then(()=>toast('Kayıtlar kopyalandı')).catch(()=>toast('Kopyalama başarısız'));
  else toast('Bu cihazda kopyalama desteklenmiyor');
}
function clearDiag(){localStorage.removeItem(DIAG_KEY);refreshDiag();toast('Hata kayıtları temizlendi');}
"""
if "const DIAG_KEY = 'ds_diag_logs';" not in s:
    if marker not in s:
        raise SystemExit("playSong fonksiyonu bulunamadı.")
    s = s.replace(marker, js + "\n" + marker, 1)

s = s.replace("  updateUI(song);\n  updateMS(song, true);\n  hlCard(song.id);\n  setLoading(true);",
              "  diagLog('PLAY_REQUEST', 'src='+playUrl);\n  updateUI(song);\n  updateMS(song, false);\n  hlCard(song.id);\n  setLoading(true);\n  diagLog('WAITING_FOR_AUDIO', 'networkState='+aud.networkState+' readyState='+aud.readyState);")
s = s.replace("      console.error('[play err]', err);",
              "      console.error('[play err]', err);\n      diagLog('PLAY_PROMISE_ERROR', (err?.name||'Error')+': '+(err?.message||String(err)));")
s = s.replace("aud.addEventListener('playing', () => {\n",
              "aud.addEventListener('playing', () => {\n  diagLog('PLAYING_EVENT', 'currentTime='+aud.currentTime+' readyState='+aud.readyState);\n")
s = s.replace("aud.addEventListener('waiting', () => {\n",
              "aud.addEventListener('waiting', () => {\n  diagLog('WAITING_EVENT', 'networkState='+aud.networkState+' readyState='+aud.readyState);\n")
s = s.replace("aud.addEventListener('error', () => {\n",
              "aud.addEventListener('error', () => {\n  const me=aud.error; diagLog('AUDIO_ERROR', me ? ('code='+me.code+' message='+me.message+' networkState='+aud.networkState+' readyState='+aud.readyState) : 'unknown');\n")
s = s.replace("aud.addEventListener('loadedmetadata', () => {\n  if (Q[idx]) updateMS(Q[idx], true);",
              "aud.addEventListener('loadedmetadata', () => {\n  diagLog('METADATA_LOADED', 'duration='+aud.duration+' readyState='+aud.readyState);\n  if (Q[idx]) updateMS(Q[idx], false);")

p.write_text(s, encoding="utf-8")
print(f"Playback diagnostics and header cleanup applied to {p}.")
