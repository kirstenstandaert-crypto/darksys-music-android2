from pathlib import Path
p=Path('DARKSYS_MUSIC_Android/app/src/main/python/app.py')
s=p.read_text(encoding='utf-8')
if 'last_stream_response' not in s:
    s=s.replace("last_stream_error = {'video_id': '', 'message': '', 'time': 0}\n", "last_stream_error = {'video_id': '', 'message': '', 'time': 0}\nlast_stream_response = {'video_id': '', 'status': 0, 'content_type': '', 'content_length': '', 'content_range': '', 'prefix_hex': '', 'message': '', 'time': 0}\n")
old="""        response_headers = {'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store'}
        for header in ('Content-Type', 'Content-Length', 'Content-Range', 'Last-Modified', 'ETag'):
            value = upstream.headers.get(header)
            if value:
                response_headers[header] = value
        response_headers['Content-Type'] = 'audio/mp4'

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
"""
new="""        upstream_type = upstream.headers.get('Content-Type', '')
        upstream_length = upstream.headers.get('Content-Length', '')
        upstream_range = upstream.headers.get('Content-Range', '')
        response_headers = {'Accept-Ranges': upstream.headers.get('Accept-Ranges', 'bytes'), 'Cache-Control': 'no-store'}
        for header in ('Content-Length', 'Content-Range', 'Last-Modified', 'ETag'):
            value = upstream.headers.get(header)
            if value:
                response_headers[header] = value

        if request.method == 'HEAD':
            response_headers['Content-Type'] = upstream_type or 'application/octet-stream'
            with cache_lock:
                last_stream_response.update({'video_id': vid, 'status': upstream.status, 'content_type': upstream_type, 'content_length': upstream_length, 'content_range': upstream_range, 'prefix_hex': '', 'message': 'HEAD yanıtı', 'time': time.time()})
            upstream.close()
            return Response(status=upstream.status, headers=response_headers)

        prefix = upstream.read(64)
        prefix_text = prefix[:64].lstrip().lower()
        looks_text = prefix_text.startswith((b'<!doctype html', b'<html', b'{"error"', b'{"playabilitystatus'))
        diagnostic_message = 'İlk veri ses akışı gibi görünüyor.'
        if looks_text or ('text/html' in upstream_type.lower()) or ('application/json' in upstream_type.lower()):
            diagnostic_message = 'YouTube ses yerine metin/HTML/JSON yanıtı döndürdü.'
            with cache_lock:
                last_stream_response.update({'video_id': vid, 'status': upstream.status, 'content_type': upstream_type, 'content_length': upstream_length, 'content_range': upstream_range, 'prefix_hex': prefix[:32].hex(), 'message': diagnostic_message, 'time': time.time()})
                last_stream_error.update({'video_id': vid, 'message': f'{diagnostic_message} HTTP={upstream.status}, Content-Type={upstream_type}, ilk_bayt={prefix[:32].hex()}', 'time': time.time()})
            upstream.close()
            return Response('YouTube ses yerine hata yanıtı döndürdü. /api/diagnostics kontrol edin.', status=502, headers={'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store'})

        response_headers['Content-Type'] = upstream_type or 'audio/mp4'
        with cache_lock:
            last_stream_response.update({'video_id': vid, 'status': upstream.status, 'content_type': upstream_type, 'content_length': upstream_length, 'content_range': upstream_range, 'prefix_hex': prefix[:32].hex(), 'message': diagnostic_message, 'time': time.time()})

        def generate_audio():
            try:
                if prefix:
                    yield prefix
                while True:
                    chunk = upstream.read(64 * 1024)
                    if not chunk:
                        break
                    yield chunk
            finally:
                upstream.close()

        return Response(stream_with_context(generate_audio()), status=upstream.status,
                        headers=response_headers, direct_passthrough=True)
"""
if old in s:
    s=s.replace(old,new)
elif 'Inspect the first bytes before passing the stream to WebView' not in s and "prefix = upstream.read(64)" not in s:
    raise SystemExit('Proxy response block not found; refusing to patch')
s=s.replace("return jsonify({'last_stream_error': err, 'cached_streams': count})", "return jsonify({'last_stream_error': err, 'last_stream_response': dict(last_stream_response), 'cached_streams': count})")
old_js="""function refreshDiag() {
  const rows=JSON.parse(localStorage.getItem(DIAG_KEY)||'[]');
  const el=document.getElementById('diag-log');
  if(el) el.textContent=rows.length ? rows.map(x=> '['+x.time+'] '+x.stage+(x.song?' | '+x.song:'')+(x.detail?' | '+x.detail:'')).join('\\n') : 'Henüz kayıt yok.';
}
"""
new_js="""async function refreshDiag() {
  try {
    const r=await fetch('/api/diagnostics',{cache:'no-store'});
    if(r.ok){
      const d=await r.json();
      const x=d.last_stream_response||{};
      if(x.video_id && x.time){
        const stamp=new Date(x.time*1000).toLocaleString();
        const rows=JSON.parse(localStorage.getItem(DIAG_KEY)||'[]');
        const marker='SERVER_STREAM '+x.video_id+' '+x.time;
        if(!rows.some(v=>v.stage==='SERVER_STREAM' && v.detail.includes(marker))){
          rows.unshift({time:stamp,stage:'SERVER_STREAM',song:x.video_id,detail:marker+' HTTP='+x.status+' type='+x.content_type+' length='+x.content_length+' range='+x.content_range+' first64hex='+x.prefix_hex+' '+x.message});
          localStorage.setItem(DIAG_KEY,JSON.stringify(rows.slice(0,60)));
        }
      }
      const e=d.last_stream_error||{};
      if(e.message){
        const rows=JSON.parse(localStorage.getItem(DIAG_KEY)||'[]');
        const marker='SERVER_ERROR '+e.video_id+' '+e.time;
        if(!rows.some(v=>v.stage==='SERVER_ERROR' && v.detail.includes(marker))){
          rows.unshift({time:new Date((e.time||0)*1000).toLocaleString(),stage:'SERVER_ERROR',song:e.video_id||'',detail:marker+' '+e.message});
          localStorage.setItem(DIAG_KEY,JSON.stringify(rows.slice(0,60)));
        }
      }
    }
  } catch(e) { diagLog('SERVER_DIAGNOSTICS_FETCH_ERROR',e.message||e); }
  const rows=JSON.parse(localStorage.getItem(DIAG_KEY)||'[]');
  const el=document.getElementById('diag-log');
  if(el) el.textContent=rows.length ? rows.map(x=> '['+x.time+'] '+x.stage+(x.song?' | '+x.song:'')+(x.detail?' | '+x.detail:'')).join('\\n') : 'Henüz kayıt yok.';
}
"""
if old_js in s:
    s=s.replace(old_js,new_js)
elif 'SERVER_STREAM ' not in s:
    raise SystemExit('refreshDiag JS block not found')
p.write_text(s,encoding='utf-8')
print('Added server-side upstream HTTP and media-byte diagnostics to app and error-log screen.')
