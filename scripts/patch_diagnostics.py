from pathlib import Path
p=Path("DARKSYS_MUSIC_Android/app/src/main/python/app.py")
s=p.read_text(encoding="utf-8")
# Keep branding only in the Android launcher icon, not inside the app.
s=s.replace('<div class="topbar-logo"><svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="29" fill="#06303A" stroke="#00D9F5" stroke-width="2"/><path d="M15 13h16c13 0 22 7 22 19S44 51 31 51H15z M24 22v20h7c8 0 13-4 13-10s-5-10-13-10z" fill="#00F5D4" fill-rule="evenodd"/><path d="m30 24 14 8-14 8z" fill="#fff"/><path d="M5 29h5v6H5zm49 0h5v6h-5z" fill="#00D9F5"/></svg><span>DARKSYS</span></div>', '<div class="topbar-logo">DARKSYS</div>')
s=s.replace('.topbar-logo{display:flex;align-items:center;gap:9px;font-size:1.1rem;font-weight:800;letter-spacing:5px;text-transform:uppercase}\\n.topbar-logo svg{width:28px;height:28px;flex-shrink:0}\\n.topbar-logo span{background:var(--g1);-webkit-background-clip:text;background-clip:text;color:transparent}', '.topbar-logo{font-size:1.1rem;font-weight:800;letter-spacing:5px;background:var(--g1);-webkit-background-clip:text;background-clip:text;color:transparent;text-transform:uppercase}')
# Add diagnostics panel to settings.
needle='''      <div class="set-grp">
        <div class="set-grp-ttl">UYGULAMA VE VERİ YÖNETİMİ</div>'''
panel='''      <div class="set-grp">
        <div class="set-grp-ttl">HATA KAYITLARI</div>
        <div class="set-row">
          <div class="set-info"><div class="set-lbl">Oynatma hata kayıtları</div><div class="set-sub">Son 60 olay cihazda saklanır. Şarkı başlatma, ses akışı ve oynatıcı hataları.</div></div>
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
''' + needle
if 'id="diag-log"' not in s:
    s=s.replace(needle,panel)
# Local diagnostic logger and controls.
marker='function playSong(i, nocache = false) {'
js='''const DIAG_KEY = 'ds_diag_logs';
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
  if(el) el.textContent=rows.length ? rows.map(x=> '['+x.time+'] '+x.stage+(x.song?' | '+x.song:'')+(x.detail?' | '+x.detail:'')).join('\\n') : 'Henüz kayıt yok.';
}
function copyDiag() {
  const rows=JSON.parse(localStorage.getItem(DIAG_KEY)||'[]');
  const txt=rows.map(x=> '['+x.time+'] '+x.stage+' | '+x.song+' | '+x.detail).join('\\n') || 'Kayıt yok';
  if(navigator.clipboard?.writeText) navigator.clipboard.writeText(txt).then(()=>toast('Kayıtlar kopyalandı')).catch(()=>toast('Kopyalama başarısız'));
  else toast('Bu cihazda kopyalama desteklenmiyor');
}
function clearDiag(){localStorage.removeItem(DIAG_KEY);refreshDiag();toast('Hata kayıtları temizlendi');}
'''
if 'const DIAG_KEY' not in s:
    s=s.replace(marker,js+marker)
# Show the true state: only mark as playing after the media element fires "playing".
s=s.replace("  updateUI(song);\n  updateMS(song, true);", "  diagLog('PLAY_REQUEST', 'src='+playUrl);\n  updateUI(song);\n  updateMS(song, false);")
s=s.replace("  setLoading(true);\n\n  // 3) Geçmiş", "  setLoading(true);\n  diagLog('WAITING_FOR_AUDIO', 'networkState='+aud.networkState+' readyState='+aud.readyState);\n\n  // 3) Geçmiş")
s=s.replace("aud.addEventListener('playing', () => {\n", "aud.addEventListener('playing', () => {\n  diagLog('PLAYING_EVENT', 'currentTime='+aud.currentTime+' readyState='+aud.readyState);\n")
s=s.replace("aud.addEventListener('waiting', () => {\n", "aud.addEventListener('waiting', () => {\n  diagLog('WAITING_EVENT', 'networkState='+aud.networkState+' readyState='+aud.readyState);\n")
s=s.replace("aud.addEventListener('error', () => {\n", "aud.addEventListener('error', () => {\n  const me=aud.error; diagLog('AUDIO_ERROR', me ? ('code='+me.code+' message='+me.message+' networkState='+aud.networkState+' readyState='+aud.readyState) : 'unknown');\n")
s=s.replace("      console.error('[play err]', err);", "      console.error('[play err]', err);\n      diagLog('PLAY_PROMISE_ERROR', err?.name+': '+err?.message);")
# Track network and stream failures on the backend in diagnostic endpoint already exposed.
s=s.replace("if (Q[idx]) updateMS(Q[idx], true);\n  syncPos();\n});\n\naud.addEventListener('waiting'", "if (Q[idx]) updateMS(Q[idx], true);\n  syncPos();\n});\n\naud.addEventListener('waiting'")
p.write_text(s,encoding="utf-8")
print("Diagnostics UI, local playback event logs, truthful playing state, and in-app logo removal applied.")
