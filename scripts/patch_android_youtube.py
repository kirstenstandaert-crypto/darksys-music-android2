from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import re

ROOT = Path("DARKSYS_MUSIC_Android")
if not ROOT.exists():
    ROOT = Path(".")
APP = ROOT / "app/src/main/python/app.py"
GRADLE = ROOT / "app/build.gradle"
JAVA = ROOT / "app/src/main/java/com/darksys/music/MainActivity.java"

def run(args, **kwargs):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), check=True, **kwargs)

# Build QuickJS-NG for both ABIs supported by the APK. yt-dlp uses its qjs
# executable to run the EJS challenge solver on Android (Deno/Node are not
# assumed to exist on the device).
sdk = Path(os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or "/usr/local/lib/android/sdk")
ndk_root = sdk / "ndk"
ndk_versions = sorted([p for p in ndk_root.glob("*") if p.is_dir()])
if not ndk_versions:
    raise SystemExit(f"Android NDK not found under {ndk_root}")
ndk = ndk_versions[-1]
toolchain = ndk / "build/cmake/android.toolchain.cmake"
if not toolchain.exists():
    raise SystemExit(f"Android NDK toolchain missing: {toolchain}")

with tempfile.TemporaryDirectory(prefix="darksys-qjs-") as temp:
    temp = Path(temp)
    source = temp / "quickjs-ng"
    run(["git", "clone", "--depth", "1", "--branch", "v0.15.1", "https://github.com/quickjs-ng/quickjs.git", source])
    for abi in ("arm64-v8a", "armeabi-v7a"):
        build = temp / ("build-" + abi)
        run([
            "cmake", "-S", source, "-B", build,
            f"-DCMAKE_TOOLCHAIN_FILE={toolchain}",
            f"-DANDROID_ABI={abi}",
            "-DANDROID_PLATFORM=android-24",
            "-DCMAKE_BUILD_TYPE=Release",
            "-DBUILD_SHARED_LIBS=OFF",
            "-DQJS_BUILD_LIBC=ON",
            "-DQJS_BUILD_CLI_STATIC=OFF",
            "-DQJS_ENABLE_INSTALL=OFF",
            "-DCMAKE_EXE_LINKER_FLAGS=-Wl,-z,max-page-size=16384",
        ])
        run(["cmake", "--build", build, "--parallel", "2"])
        binary = build / "qjs"
        if not binary.is_file():
            candidates = list(build.rglob("qjs"))
            candidates = [p for p in candidates if p.is_file() and p.name == "qjs"]
            if not candidates:
                raise SystemExit(f"QuickJS executable not produced for {abi}")
            binary = candidates[0]
        dest = ROOT / "app/src/main/assets/quickjs" / abi / "qjs"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(binary, dest)
        dest.chmod(0o755)
        print(f"Packaged {abi} QuickJS: {dest.stat().st_size} bytes", flush=True)

# Pin the embedded Python interpreter. buildPython is only the host build
# interpreter; it does not select the Python runtime inside the APK.
gradle = GRADLE.read_text(encoding="utf-8")
if not re.search(r'chaquopy\\s*\\{\\s*defaultConfig\\s*\\{\\s*version\\s*=\\s*["\\']3\\.11["\\']', gradle):
    pattern = r'(chaquopy\\s*\\{\\s*defaultConfig\\s*\\{)'
    gradle, count = re.subn(pattern, r'\\1\\n        version = "3.11"', gradle, count=1)
    if count != 1:
        raise SystemExit("Could not pin Chaquopy embedded Python runtime to 3.11")
    GRADLE.write_text(gradle, encoding="utf-8")

# Install the EJS challenge solver package alongside yt-dlp without pulling
# every optional yt-dlp extra (some extras have native wheels unavailable on Android).
gradle = GRADLE.read_text(encoding="utf-8")
if "install 'yt-dlp-ejs'" not in gradle:
    if "install 'yt-dlp[default]'" in gradle:
        gradle = gradle.replace("install 'yt-dlp[default]'", "install 'yt-dlp'\n            install 'yt-dlp-ejs'")
    elif "install 'yt-dlp'" in gradle:
        gradle = gradle.replace("install 'yt-dlp'", "install 'yt-dlp'\n            install 'yt-dlp-ejs'")
    else:
        raise SystemExit("yt-dlp pip dependency not found in app/build.gradle")
    GRADLE.write_text(gradle, encoding="utf-8")

# Add a safe private-app copy of qjs before starting the embedded Python server.
java = JAVA.read_text(encoding="utf-8")
old = '            PyObject module = py.getModule("app");\n            module.callAttr("start_server", getFilesDir().getAbsolutePath(), 8765);'
new = '''            PyObject module = py.getModule("app");
            String quickJsPath = installQuickJsRuntime();
            if (quickJsPath != null) {
                module.callAttr("configure_js_runtime", quickJsPath);
            }
            module.callAttr("start_server", getFilesDir().getAbsolutePath(), 8765);'''
if old in java:
    java = java.replace(old, new)
elif "installQuickJsRuntime()" not in java:
    raise SystemExit("MainActivity server startup block not found")

if "private String installQuickJsRuntime()" not in java:
    imports = "import java.io.File;\n"
    if imports not in java:
        raise SystemExit("MainActivity File import not found")
    java = java.replace(imports, imports + "import java.io.InputStream;\nimport java.io.FileOutputStream;\n")
    marker = "    private void createNotificationChannel() {"
    method = '''    private String installQuickJsRuntime() {
        try {
            String abi = Build.SUPPORTED_ABIS[0];
            File target = new File(getFilesDir(), "qjs");
            if (target.exists()) target.setWritable(true, true);
            try (InputStream in = getAssets().open("quickjs/" + abi + "/qjs");
                 FileOutputStream out = new FileOutputStream(target)) {
                byte[] buffer = new byte[8192];
                int count;
                while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
                out.getFD().sync();
            }
            if (!target.setExecutable(true, true)) {
                throw new IllegalStateException("qjs executable permission could not be set");
            }
            target.setReadable(true, true);
            target.setWritable(false, false);
            android.util.Log.i("DARKSYS", "QuickJS runtime installed for " + abi);
            return target.getAbsolutePath();
        } catch (Exception e) {
            android.util.Log.e("DARKSYS", "QuickJS runtime unavailable; YouTube challenge solving may fail", e);
            return null;
        }
    }

'''
    if marker not in java:
        raise SystemExit("MainActivity insertion point not found")
    java = java.replace(marker, method + marker)
JAVA.write_text(java, encoding="utf-8")

# Replace the restrictive M4A-only extractor and make the selected codec
# explicit to the Flask proxy. Keep the patch idempotent.
source = APP.read_text(encoding="utf-8")
if "def configure_js_runtime(" not in source:
    anchor = "_ydl_local   = threading.local()\n"
    if anchor not in source:
        raise SystemExit("yt-dlp thread-local anchor not found")
    source = source.replace(anchor, anchor + "JS_RUNTIME_PATH = ''\n\n\ndef configure_js_runtime(path):\n    global JS_RUNTIME_PATH\n    candidate = str(path or '')\n    if candidate and os.path.isfile(candidate):\n        os.chmod(candidate, 0o700)\n        JS_RUNTIME_PATH = candidate\n        os.environ['PATH'] = os.path.dirname(candidate) + os.pathsep + os.environ.get('PATH', '')\n        print(f'[yt-dlp JS runtime] QuickJS enabled: {candidate}', flush=True)\n        return True\n    print('[yt-dlp JS runtime] QuickJS unavailable', flush=True)\n    return False\n")

start = source.index("def _get_ydl(quality):")
end = source.index("\ndef warm_cache(", start)
replacement = r'''def _get_ydl(quality):
    attr = f'ydl_{quality}'
    ydl = getattr(_ydl_local, attr, None)
    if ydl is None:
        # Prefer AAC/M4A, then WebM/Opus, then any audio-only format,
        # and finally a muxed format which contains audio.
        fmt = (
            'bestaudio[ext=m4a][acodec^=mp4a]/'
            'bestaudio[ext=webm][acodec^=opus]/'
            'bestaudio/best[acodec!=none]'
        )
        if quality != 'high':
            fmt = (
                'bestaudio[abr<=96][ext=m4a][acodec^=mp4a]/'
                'bestaudio[abr<=96][ext=webm][acodec^=opus]/'
                'bestaudio/best[acodec!=none]'
            )
        params = {
            'format': fmt,
            'noplaylist': True,
            'quiet': True,
            'no_warnings': False,
            'nocheckcertificate': True,
            'socket_timeout': 30,
            'retries': 3,
            'extractor_retries': 3,
            'fragment_retries': 3,
            'geo_bypass': True,
            'cachedir': False,
            'skip_download': True,
            'js_runtimes': {'quickjs': {'path': JS_RUNTIME_PATH}} if JS_RUNTIME_PATH else {},
        }
        ydl = yt_dlp.YoutubeDL(params)
        setattr(_ydl_local, attr, ydl)
    return ydl


def _extract_sync(v_id, quality):
    try:
        ydl = _get_ydl(quality)
        info = ydl.extract_info(f'https://www.youtube.com/watch?v={v_id}', download=False)
        if not info:
            raise RuntimeError('YouTube boş video bilgisi döndürdü.')

        selected = []
        if isinstance(info, dict):
            if info.get('url') and str(info.get('acodec') or 'none').lower() != 'none':
                selected.append(info)
            selected.extend(info.get('requested_formats') or [])
            selected.extend(info.get('requested_downloads') or [])

        def usable(item):
            return isinstance(item, dict) and item.get('url') and str(item.get('acodec') or 'none').lower() != 'none'

        chosen = next((item for item in selected if usable(item)), None)
        if not chosen and isinstance(info, dict):
            available = [item for item in (info.get('formats') or []) if usable(item)]
            priority = {'m4a': 0, 'mp4': 1, 'webm': 2, 'mp3': 3, 'aac': 4}
            available.sort(key=lambda item: (
                priority.get(str(item.get('ext') or '').lower(), 8),
                -(float(item.get('abr') or item.get('tbr') or 0))
            ))
            chosen = available[0] if available else None

        if not chosen:
            formats = []
            for item in (info.get('formats') or []) if isinstance(info, dict) else []:
                formats.append(f"{item.get('format_id')}:{item.get('ext')}/{item.get('acodec')}")
            raise RuntimeError('Kullanılabilir ses formatı bulunamadı. yt-dlp formats: ' + ', '.join(formats[:15]))

        url = chosen['url']
        ext = str(chosen.get('ext') or info.get('ext') or '').lower()
        codec = str(chosen.get('acodec') or '').lower()
        headers = dict(chosen.get('http_headers') or info.get('http_headers') or {})
        headers['X-DARKSYS-EXT'] = ext
        headers.setdefault('User-Agent', 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36')
        headers.setdefault('Referer', 'https://www.youtube.com/')
        headers.setdefault('Accept', '*/*')
        headers['Accept-Encoding'] = 'identity'
        with cache_lock:
            stream_cache[f"{v_id}:{quality}"] = (url, headers, time.time())
            last_stream_error.update({'video_id': v_id, 'message': '', 'time': time.time()})
        print(f"[yt-dlp selected] {v_id}: {ext}/{codec}", flush=True)
        return (url, headers)

    except Exception as e:
        with cache_lock:
            last_stream_error.update({'video_id': v_id, 'message': str(e)[:700], 'time': time.time()})
        print(f'[yt-dlp error] {v_id}: {e}', flush=True)
        return None
'''
source = source[:start] + replacement + source[end:]

# Do not forward the internal extension hint to googlevideo; use it only
# when the upstream Content-Type is generic or missing.
source = source.replace(
    "if k.lower() not in ('host', 'content-length', 'range', 'connection')}",
    "if k.lower() not in ('host', 'content-length', 'range', 'connection', 'x-darksys-ext')}"
)
source = source.replace(
    "    headers['Accept-Encoding'] = 'identity'\n    if request.headers.get('Range'):",
    "    format_ext = str(base_headers.get('X-DARKSYS-EXT') or '').lower()\n    headers['Accept-Encoding'] = 'identity'\n    if request.headers.get('Range'):"
)
source = source.replace(
    "        response_headers['Content-Type'] = upstream_type or 'audio/mp4'",
    """        fallback_types = {'m4a': 'audio/mp4', 'mp4': 'audio/mp4', 'webm': 'audio/webm', 'mp3': 'audio/mpeg', 'aac': 'audio/aac'}
        actual_type = upstream_type
        if not actual_type or 'octet-stream' in actual_type.lower():
            actual_type = fallback_types.get(format_ext, 'application/octet-stream')
        response_headers['Content-Type'] = actual_type"""
)

# Improve radio-origin playback and make transport controls observable.
source = source.replace(
    "function startRadio(song) {\n  regSongs([song]);",
    "function startRadio(song) {\n  settings.radio = true;\n  regSongs([song]);"
)
source = source.replace(
    "function nextSong() {\n  if (!Q.length) return;",
    "function nextSong() {\n  diagLog('NEXT_BUTTON', 'idx='+idx+' queue='+Q.length+' radio='+!!settings.radio+' repeat='+repeat+' shuffle='+!!shuffle);\n  if (!Q.length) { toast('Çalma kuyruğu boş'); return; }"
)
source = source.replace(
    "function prevSong() {\n  if (aud.currentTime > 3)",
    "function prevSong() {\n  diagLog('PREV_BUTTON', 'idx='+idx+' queue='+Q.length+' time='+aud.currentTime);\n  if (aud.currentTime > 3)"
)

APP.write_text(source, encoding="utf-8")
print("QuickJS runtime, yt-dlp EJS, flexible audio formats, MIME fallback, and radio controls patched.")
