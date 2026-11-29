from pathlib import Path
import re

root = Path("DARKSYS_MUSIC_Android")
if not root.exists():
    root = Path(".")
app = root / "app/src/main/python/app.py"
s = app.read_text(encoding="utf-8")

start = s.index("def _get_ydl(quality):")
end = s.index("\ndef warm_cache(", start)

replacement = r'''def _get_ydl(quality):
    attr = f'ydl_{quality}'
    ydl = getattr(_ydl_local, attr, None)
    if ydl is None:
        # Strict AAC/M4A only. Never silently fall back to WebM/Opus.
        fmt = (
            'bestaudio[ext=m4a][acodec^=mp4a]'
            if quality == 'high'
            else 'bestaudio[ext=m4a][acodec^=mp4a][abr<=96]/bestaudio[ext=m4a][acodec^=mp4a]'
        )
        ydl = yt_dlp.YoutubeDL({
            'format': fmt,
            'noplaylist': True,
            'quiet': True,
            'no_warnings': True,
            'nocheckcertificate': True,
            'socket_timeout': 25,
            'retries': 3,
            'extractor_retries': 3,
            'fragment_retries': 3,
            'geo_bypass': True,
            'cachedir': False,
            'skip_download': True,
            'extractor_args': {'youtube': {'player_client': ['web', 'ios']}},
        })
        setattr(_ydl_local, attr, ydl)
    return ydl


def _extract_sync(v_id, quality):
    try:
        ydl = _get_ydl(quality)
        info = ydl.extract_info(f'https://www.youtube.com/watch?v={v_id}', download=False)
        if not info:
            raise RuntimeError('YouTube boş video bilgisi döndürdü.')

        # yt-dlp may put the actual selected audio stream in requested_formats.
        candidates = []
        if isinstance(info, dict):
            candidates.append(info)
            candidates.extend(info.get('requested_formats') or [])
            candidates.extend(info.get('requested_downloads') or [])
            candidates.extend(info.get('formats') or [])

        chosen = None
        for item in candidates:
            if not isinstance(item, dict) or not item.get('url'):
                continue
            ext = str(item.get('ext') or '').lower()
            codec = str(item.get('acodec') or '').lower()
            if ext == 'm4a' and codec.startswith('mp4a'):
                chosen = item
                break

        if not chosen:
            available = []
            for item in candidates:
                if isinstance(item, dict) and item.get('url'):
                    available.append(f"{item.get('ext')}/{item.get('acodec')}")
            raise RuntimeError('AAC/M4A bulunamadı. Bulunan formatlar: ' + ', '.join(available[:12]))

        url = chosen['url']
        headers = dict(chosen.get('http_headers') or info.get('http_headers') or {})
        headers.setdefault('User-Agent', 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36')
        headers.setdefault('Referer', 'https://www.youtube.com/')
        headers.setdefault('Accept', '*/*')
        headers['Accept-Encoding'] = 'identity'
        with cache_lock:
            stream_cache[f"{v_id}:{quality}"] = (url, headers, time.time())
            last_stream_error.update({'video_id': v_id, 'message': '', 'time': time.time()})
        print(f"[yt-dlp selected] {v_id}: {chosen.get('ext')}/{chosen.get('acodec')}", flush=True)
        return (url, headers)

    except Exception as e:
        with cache_lock:
            last_stream_error.update({'video_id': v_id, 'message': str(e)[:500], 'time': time.time()})
        print(f'[yt-dlp error] {v_id}: {e}', flush=True)
        return None
'''
s = s[:start] + replacement + s[end:]

# Make server-side extraction failures explicit instead of returning an opaque media-format error.
s = s.replace(
    "return Response('Desteklenen AAC/M4A ses akışı bulunamadı. Lütfen farklı bir parça deneyin.', status=415, headers={'Content-Type': 'text/plain; charset=utf-8'})",
    "return Response('Ses akışı alınamadı: ' + str(last_stream_error.get('message') or 'YouTube uygun AAC/M4A akışı döndürmedi.'), status=502, headers={'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store'})"
)

app.write_text(s, encoding="utf-8")
print("Replaced YouTube extraction with strict AAC/M4A candidate selection and explicit server errors.")
