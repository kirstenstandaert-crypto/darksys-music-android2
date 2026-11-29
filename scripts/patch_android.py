from pathlib import Path
import sys

ROOT = Path("DARKSYS_MUSIC_Android")
APP = ROOT / "app/src/main/python/app.py"
JAVA = ROOT / "app/src/main/java/com/darksys/music/MainActivity.java"
MANIFEST = ROOT / "app/src/main/AndroidManifest.xml"
ICON = ROOT / "app/src/main/res/drawable/ic_launcher.xml"

s = APP.read_text(encoding="utf-8")
s = s.replace(
    "from flask import Flask, render_template_string, request, jsonify, Response, redirect",
    "from flask import Flask, render_template_string, request, jsonify, Response, redirect, stream_with_context"
)
if "import urllib.request" not in s:
    s = s.replace("import yt_dlp\n", "import yt_dlp\nimport urllib.request\nimport urllib.error\n")
s = s.replace("stream_cache = {}   # key -> (url, ts)",
              "stream_cache = {}   # key -> (url, headers, ts)\nlast_stream_error = {'video_id': '', 'message': '', 'time': 0}")

old = """        fmt = (
            'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best'
            if quality == 'high'
            else 'bestaudio[abr<=70]/worstaudio[ext=m4a]/worstaudio/bestaudio'
        )
        ydl = yt_dlp.YoutubeDL({
            'format': fmt,
            'noplaylist': True,
            'quiet': True,
            'no_warnings': True,
            'nocheckcertificate': True,
            'socket_timeout': 10,
            'retries': 2,
            'geo_bypass': True,
            'cachedir': False,
            'skip_download': True,
        })"""
new = """        # AAC/M4A is the safest audio format for Android WebView.
        fmt = (
            'bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]/bestaudio'
            if quality == 'high'
            else 'bestaudio[ext=m4a][abr<=96]/bestaudio[ext=m4a]/bestaudio'
        )
        ydl = yt_dlp.YoutubeDL({
            'format': fmt,
            'noplaylist': True,
            'quiet': True,
            'no_warnings': True,
            'nocheckcertificate': True,
            'socket_timeout': 20,
            'retries': 3,
            'extractor_retries': 3,
            'fragment_retries': 3,
            'geo_bypass': True,
            'cachedir': False,
            'skip_download': True,
            'extractor_args': {'youtube': {'player_client': ['android', 'ios']}},
        })"""
if old in s:
    s = s.replace(old, new)

old = """        url = info.get('url')
        if not url and info.get('requested_formats'):
            url = info['requested_formats'][0].get('url')
        if url:
            with cache_lock:
                stream_cache[f"{v_id}:{quality}"] = (url, time.time())
        return url
    except Exception as e:
        print(f'[yt-dlp error] {v_id}: {e}', flush=True)
        return None"""
new = """        url = info.get('url')
        if not url and info.get('requested_formats'):
            url = info['requested_formats'][0].get('url')
        if not url and info.get('formats'):
            audio_formats = [f for f in info['formats'] if f.get('url') and f.get('acodec') not in (None, 'none')]
            if audio_formats:
                audio_formats.sort(key=lambda f: (f.get('ext') == 'm4a', f.get('abr') or 0), reverse=True)
                url = audio_formats[0]['url']
                info['http_headers'] = audio_formats[0].get('http_headers') or info.get('http_headers') or {}
        if url:
            headers = dict(info.get('http_headers') or {})
            headers.setdefault('User-Agent', 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36')
            headers.setdefault('Referer', 'https://www.youtube.com/')
            headers.setdefault('Accept', '*/*')
            headers['Accept-Encoding'] = 'identity'
            with cache_lock:
                stream_cache[f"{v_id}:{quality}"] = (url, headers, time.time())
            return (url, headers)
        raise RuntimeError('YouTube ses formatı döndürmedi.')
    except Exception as e:
        with cache_lock:
            last_stream_error.update({'video_id': v_id, 'message': str(e)[:500], 'time': time.time()})
        print(f'[yt-dlp error] {v_id}: {e}', flush=True)
        return None"""
if old in s:
    s = s.replace(old, new)

s = s.replace(
"""        if not nocache and key in stream_cache:
            url, ts = stream_cache[key]
            if now - ts < CACHE_TTL:
                return None""",
"""        if not nocache and key in stream_cache:
            url, headers, ts = stream_cache[key]
            if now - ts < CACHE_TTL:
                return None"""
)
s = s.replace(
"""        if not nocache and key in stream_cache:
            url, ts = stream_cache[key]
            if now - ts < CACHE_TTL:
                return url
    fut = warm_cache(v_id, quality, nocache=nocache)
    if fut is None:
        with cache_lock:
            entry = stream_cache.get(key)
            return entry[0] if entry else None
    try:
        return fut.result(timeout=20)
    except Exception as e:
        print(f'[fetch error] {v_id}: {e}', flush=True)
        return None""",
"""        if not nocache and key in stream_cache:
            url, headers, ts = stream_cache[key]
            if now - ts < CACHE_TTL:
                return (url, headers)
    fut = warm_cache(v_id, quality, nocache=nocache)
    if fut is None:
        with cache_lock:
            entry = stream_cache.get(key)
            return (entry[0], entry[1]) if entry else None
    try:
        return fut.result(timeout=35)
    except Exception as e:
        with cache_lock:
            last_stream_error.update({'video_id': v_id, 'message': str(e)[:500], 'time': time.time()})
        print(f'[fetch error] {v_id}: {e}', flush=True)
        return None"""
)

s = s.replace(
    "if (!settings.radio) { setPS(false); return; }",
    "if (!settings.radio) { isSwitching = false; setLoading(false); setPS(false); toast('⚠️ Bu parça oynatılamadı veya bağlantı kesildi'); return; }"
)

a = s.find("@app.route('/play/<vid>')")
b = s.find("@app.route('/api/clear-cache'", a)
if a >= 0 and b > a:
    route = """@app.route('/play/<vid>', methods=['GET', 'HEAD'])
def api_play(vid):
    vid = vid.strip()
    q = request.args.get('q', 'high').strip()
    nocache = request.args.get('nocache', '0') == '1'
    nxt = request.args.get('next', '').strip()
    if nxt:
        for nid in nxt.split(',')[:3]:
            nid = nid.strip()
            if nid and nid != vid:
                warm_cache(nid, q)

    meta = _fetch_url(vid, q, nocache=nocache)
    print(f"[PLAY] {vid} -> {'OK' if meta else 'FAIL'}", flush=True)
    if not meta:
        return Response('YouTube ses bağlantısı alınamadı.', status=502)

    url, base_headers = meta
    headers = {k: v for k, v in base_headers.items()
               if k.lower() not in ('host', 'content-length', 'range', 'connection')}
    headers['Accept-Encoding'] = 'identity'
    if request.headers.get('Range'):
        headers['Range'] = request.headers['Range']

    try:
        upstream_req = urllib.request.Request(url, headers=headers, method=request.method)
        upstream = urllib.request.urlopen(upstream_req, timeout=30)
        response_headers = {'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store'}
        for header in ('Content-Type', 'Content-Length', 'Content-Range', 'Last-Modified', 'ETag'):
            value = upstream.headers.get(header)
            if value:
                response_headers[header] = value
        response_headers.setdefault('Content-Type', 'audio/mp4')

        if request.method == 'HEAD':
            status = upstream.status
            upstream.close()
            return Response(status=status, headers=response_headers)

        def generate_audio():
            try:
                while True:
                    chunk = upstream.read(64 * 1024)
                    if not chunk:
                        break
                    yield chunk
            finally:
                upstream.close()

        return Response(stream_with_context(generate_audio()), status=upstream.status,
                        headers=response_headers, direct_passthrough=True)
    except urllib.error.HTTPError as e:
        with cache_lock:
            last_stream_error.update({'video_id': vid, 'message': f'YouTube HTTP {e.code}: {e.reason}', 'time': time.time()})
        print(f'[stream proxy error] {vid}: HTTP {e.code} {e.reason}', flush=True)
        return Response('YouTube ses akışı reddetti.', status=e.code)
    except Exception as e:
        with cache_lock:
            last_stream_error.update({'video_id': vid, 'message': str(e)[:500], 'time': time.time()})
        print(f'[stream proxy error] {vid}: {e}', flush=True)
        return Response('Ses akışı başlatılamadı.', status=502)

@app.route('/api/diagnostics')
def api_diagnostics():
    with cache_lock:
        err = dict(last_stream_error)
        count = len(stream_cache)
    return jsonify({'last_stream_error': err, 'cached_streams': count})

"""
    s = s[:a] + route + s[b:]

if "url, ts = stream_cache[key]" in s or "stream_cache[key][1]" in s:
    raise SystemExit("Old cache tuple references remain; aborting patch.")

# App header logo.
s = s.replace(
    ".topbar-logo{font-size:1.1rem;font-weight:800;letter-spacing:5px;\\n  background:var(--g1);-webkit-background-clip:text;background-clip:text;color:transparent;text-transform:uppercase}",
    ".topbar-logo{display:flex;align-items:center;gap:9px;font-size:1.1rem;font-weight:800;letter-spacing:5px;text-transform:uppercase}\\n.topbar-logo svg{width:28px;height:28px;flex-shrink:0}\\n.topbar-logo span{background:var(--g1);-webkit-background-clip:text;background-clip:text;color:transparent}"
)
s = s.replace(
    '<div class="topbar-logo">DARKSYS</div>',
    '<div class="topbar-logo"><svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="29" fill="#06303A" stroke="#00D9F5" stroke-width="2"/><path d="M15 13h16c13 0 22 7 22 19S44 51 31 51H15z M24 22v20h7c8 0 13-4 13-10s-5-10-13-10z" fill="#00F5D4" fill-rule="evenodd"/><path d="m30 24 14 8-14 8z" fill="#fff"/><path d="M5 29h5v6H5zm49 0h5v6h-5z" fill="#00D9F5"/></svg><span>DARKSYS</span></div>'
)
APP.write_text(s, encoding="utf-8")

j = JAVA.read_text(encoding="utf-8")
if "import android.app.NotificationChannel;" not in j:
    j = j.replace(
        "import android.app.Activity;\n",
        "import android.app.Activity;\nimport android.app.NotificationChannel;\nimport android.app.NotificationManager;\nimport android.Manifest;\nimport android.content.pm.PackageManager;\nimport android.os.Build;\n"
    )
if "createNotificationChannel();" not in j:
    j = j.replace("        setContentView(root);\n\n        try {",
                  "        setContentView(root);\n        createNotificationChannel();\n\n        try {")
if "requestNotificationPermissionIfNeeded();" not in j:
    j = j.replace(
        """            new Handler(Looper.getMainLooper()).postDelayed(
                () -> webView.loadUrl("http://127.0.0.1:8765/"), 650
            );""",
        """            new Handler(Looper.getMainLooper()).postDelayed(() -> {
                webView.loadUrl("http://127.0.0.1:8765/");
                requestNotificationPermissionIfNeeded();
            }, 650);"""
    )
if "private void createNotificationChannel()" not in j:
    methods = """
    private void createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel channel = new NotificationChannel(
                "darksys_playback", "DARKSYS MUSIC", NotificationManager.IMPORTANCE_LOW
            );
            channel.setDescription("DARKSYS MUSIC oynatma bildirimleri");
            NotificationManager manager = getSystemService(NotificationManager.class);
            if (manager != null) manager.createNotificationChannel(channel);
        }
    }

    private void requestNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1001);
        }
    }

"""
    j = j.replace("    @Override\n    public void onBackPressed() {", methods + "    @Override\n    public void onBackPressed() {")
JAVA.write_text(j, encoding="utf-8")

m = MANIFEST.read_text(encoding="utf-8")
if "android.permission.POST_NOTIFICATIONS" not in m:
    m = m.replace(
        '<uses-permission android:name="android.permission.INTERNET" />',
        '<uses-permission android:name="android.permission.INTERNET" />\n    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />'
    )
if 'android:icon="@drawable/ic_launcher"' not in m:
    m = m.replace(
        'android:label="DARKSYS MUSIC"',
        'android:label="DARKSYS MUSIC"\n        android:icon="@drawable/ic_launcher"\n        android:roundIcon="@drawable/ic_launcher"'
    )
MANIFEST.write_text(m, encoding="utf-8")

ICON.parent.mkdir(parents=True, exist_ok=True)
ICON.write_text("""<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#050A12" android:pathData="M0,0h108v108h-108z" />
    <path android:fillColor="#06303A" android:pathData="M54,5a49,49 0,1 0,0 98a49,49 0,1 0,0 -98" />
    <path android:fillColor="#00D9F5" android:pathData="M12,50h9v8h-9zM23,42h7v24h-7zM32,34h6v40h-6zM70,34h6v40h-6zM79,42h7v24h-7zM88,50h8v8h-8z" />
    <path android:fillColor="#00F5D4" android:fillType="evenOdd" android:pathData="M27,19h27c22,0 37,14 37,35s-15,35 -37,35h-27z M42,34v40h12c13,0 22,-8 22,-20s-9,-20 -22,-20z" />
    <path android:fillColor="#FFFFFF" android:pathData="M49,42l23,12 -23,12z" />
</vector>
""", encoding="utf-8")

print("Patched: local audio proxy, AAC-first extraction, Android notification permission and DARKSYS logo.")
