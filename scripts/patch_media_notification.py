from pathlib import Path

ROOT = Path("DARKSYS_MUSIC_Android")
if not ROOT.exists(): ROOT = Path(".")
JAVA = ROOT / "app/src/main/java/com/darksys/music/MainActivity.java"
APP = ROOT / "app/src/main/python/app.py"
j = JAVA.read_text(encoding="utf-8")

imports = [
"import android.app.Notification;\n", "import android.app.PendingIntent;\n",
"import android.content.Intent;\n", "import android.graphics.Bitmap;\n",
"import android.graphics.BitmapFactory;\n", "import android.media.MediaMetadata;\n",
"import android.media.session.MediaSession;\n", "import android.media.session.PlaybackState;\n",
"import android.webkit.JavascriptInterface;\n", "import java.net.HttpURLConnection;\n",
"import java.net.URL;\n"]
for imp in imports:
    if imp.strip() not in j:
        j = j.replace("import android.app.Activity;\n", "import android.app.Activity;\n" + imp)

if "private MediaSession mediaSession;" not in j:
    j = j.replace("    private boolean serverStarted = false;\n", """    private boolean serverStarted = false;
    private MediaSession mediaSession;
    private String currentTitle = "DARKSYS MUSIC", currentArtist = "Müzik çalar";
    private String currentArtworkUrl = "";
    private Bitmap currentArtwork;
    private boolean currentPlaying = false;
    private static final String NOTIFICATION_CHANNEL = "darksys_playback";
    private static final int NOTIFICATION_ID = 4102;
""")
if 'webView.addJavascriptInterface(new PlaybackBridge(), "DarksysBridge");' not in j:
    j = j.replace("        webView.setWebChromeClient(new WebChromeClient());\n",
        "        webView.setWebChromeClient(new WebChromeClient());\n        webView.addJavascriptInterface(new PlaybackBridge(), \"DarksysBridge\");\n")
if "initMediaSession();" not in j:
    j = j.replace("        createNotificationChannel();\n", "        createNotificationChannel();\n        initMediaSession();\n")

methods = r'''
    private void initMediaSession() {
        mediaSession = new MediaSession(this, "DARKSYS MUSIC");
        mediaSession.setFlags(MediaSession.FLAG_HANDLES_MEDIA_BUTTONS | MediaSession.FLAG_HANDLES_TRANSPORT_CONTROLS);
        mediaSession.setCallback(new MediaSession.Callback() {
            @Override public void onPlay() { dispatchToPlayer("togglePlay()"); }
            @Override public void onPause() { dispatchToPlayer("togglePlay()"); }
            @Override public void onSkipToNext() { dispatchToPlayer("nextSong()"); }
            @Override public void onSkipToPrevious() { dispatchToPlayer("prevSong()"); }
            @Override public void onStop() { dispatchToPlayer("togglePlay()"); }
        });
        mediaSession.setActive(true);
    }

    private void dispatchToPlayer(String js) {
        runOnUiThread(() -> { if (webView != null) webView.evaluateJavascript(js, null); });
    }

    private class PlaybackBridge {
        @JavascriptInterface
        public void updateTrack(String title, String artist, String artworkUrl, boolean playing) {
            runOnUiThread(() -> {
                currentTitle = title == null || title.isEmpty() ? "DARKSYS MUSIC" : title;
                currentArtist = artist == null || artist.isEmpty() ? "Bilinmeyen sanatçı" : artist;
                currentPlaying = playing;
                String art = artworkUrl == null ? "" : artworkUrl;
                if (!art.equals(currentArtworkUrl)) {
                    currentArtworkUrl = art;
                    currentArtwork = null;
                    if (!art.isEmpty()) loadArtwork(art);
                }
                refreshMediaNotification();
            });
        }
    }

    private void loadArtwork(String uri) {
        new Thread(() -> {
            HttpURLConnection c = null;
            try {
                c = (HttpURLConnection) new URL(uri).openConnection();
                c.setConnectTimeout(5000); c.setReadTimeout(5000); c.connect();
                Bitmap b = BitmapFactory.decodeStream(c.getInputStream());
                if (b != null && uri.equals(currentArtworkUrl)) {
                    currentArtwork = b;
                    runOnUiThread(this::refreshMediaNotification);
                }
            } catch (Exception e) {
                android.util.Log.w("DARKSYS", "Artwork load failed", e);
            } finally { if (c != null) c.disconnect(); }
        }).start();
    }

    private PendingIntent notificationIntent(String action, int code) {
        Intent i = new Intent(this, MainActivity.class);
        i.setAction("com.darksys.music.MEDIA_" + action);
        i.addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= 23) flags |= PendingIntent.FLAG_IMMUTABLE;
        return PendingIntent.getActivity(this, code, i, flags);
    }

    private void refreshMediaNotification() {
        if (mediaSession == null) return;
        try {
            MediaMetadata.Builder md = new MediaMetadata.Builder()
                .putString(MediaMetadata.METADATA_KEY_TITLE, currentTitle)
                .putString(MediaMetadata.METADATA_KEY_ARTIST, currentArtist)
                .putString(MediaMetadata.METADATA_KEY_ALBUM, "DARKSYS MUSIC");
            if (currentArtwork != null) {
                md.putBitmap(MediaMetadata.METADATA_KEY_ART, currentArtwork);
                md.putBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART, currentArtwork);
            }
            mediaSession.setMetadata(md.build());
            long actions = PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE |
                PlaybackState.ACTION_PLAY_PAUSE | PlaybackState.ACTION_SKIP_TO_NEXT |
                PlaybackState.ACTION_SKIP_TO_PREVIOUS | PlaybackState.ACTION_STOP;
            mediaSession.setPlaybackState(new PlaybackState.Builder().setActions(actions)
                .setState(currentPlaying ? PlaybackState.STATE_PLAYING : PlaybackState.STATE_PAUSED,
                    PlaybackState.PLAYBACK_POSITION_UNKNOWN, currentPlaying ? 1f : 0f).build());
            mediaSession.setActive(true);

            Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(this, NOTIFICATION_CHANNEL) : new Notification.Builder(this);
            b.setSmallIcon(android.R.drawable.ic_media_play)
                .setContentTitle(currentTitle).setContentText(currentArtist)
                .setContentIntent(notificationIntent("OPEN", 4103))
                .setVisibility(Notification.VISIBILITY_PUBLIC)
                .setCategory(Notification.CATEGORY_TRANSPORT)
                .setOnlyAlertOnce(true).setShowWhen(false).setOngoing(currentPlaying)
                .addAction(new Notification.Action.Builder(android.R.drawable.ic_media_previous,
                    "Önceki", notificationIntent("PREVIOUS", 4104)).build())
                .addAction(new Notification.Action.Builder(
                    currentPlaying ? android.R.drawable.ic_media_pause : android.R.drawable.ic_media_play,
                    currentPlaying ? "Duraklat" : "Oynat", notificationIntent("TOGGLE", 4105)).build())
                .addAction(new Notification.Action.Builder(android.R.drawable.ic_media_next,
                    "Sonraki", notificationIntent("NEXT", 4106)).build())
                .setStyle(new Notification.MediaStyle().setMediaSession(mediaSession.getSessionToken())
                    .setShowActionsInCompactView(0, 1, 2));
            if (currentArtwork != null) b.setLargeIcon(currentArtwork);
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.notify(NOTIFICATION_ID, b.build());
        } catch (SecurityException e) {
            android.util.Log.w("DARKSYS", "Notification permission denied", e);
        } catch (Exception e) {
            android.util.Log.e("DARKSYS", "Media notification update failed", e);
        }
    }

    private void handleMediaIntent(Intent i) {
        if (i == null || i.getAction() == null) return;
        switch (i.getAction()) {
            case "com.darksys.music.MEDIA_PREVIOUS": dispatchToPlayer("prevSong()"); break;
            case "com.darksys.music.MEDIA_NEXT": dispatchToPlayer("nextSong()"); break;
            case "com.darksys.music.MEDIA_TOGGLE": dispatchToPlayer("togglePlay()"); break;
        }
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent); setIntent(intent); handleMediaIntent(intent);
    }

'''
if "private void initMediaSession()" not in j:
    j = j.replace("    private void createNotificationChannel() {", methods + "    private void createNotificationChannel() {")
if "handleMediaIntent(getIntent());" not in j:
    j = j.replace("        createNotificationChannel();\n        initMediaSession();\n",
                  "        createNotificationChannel();\n        initMediaSession();\n        handleMediaIntent(getIntent());\n")
if "mediaSession.release();" not in j:
    j = j.replace("        super.onDestroy();\n", """        if (mediaSession != null) { mediaSession.setActive(false); mediaSession.release(); mediaSession = null; }
        super.onDestroy();
""")
JAVA.write_text(j, encoding="utf-8")

src = APP.read_text(encoding="utf-8")
if "function notifyNativePlayback(song, playing)" not in src:
    anchor = "// ── MEDIA SESSION ───────────────────────────────────────────────────"
    helper = """function notifyNativePlayback(song, playing) {
  try {
    if (window.DarksysBridge && song) window.DarksysBridge.updateTrack(
      song.title || 'DARKSYS MUSIC', song.artist || 'Bilinmeyen sanatçı',
      song.thumb || '', !!playing);
  } catch(e) { diagLog('NATIVE_NOTIFICATION_ERROR', e.message || e); }
}

"""
    if anchor not in src: raise SystemExit("Media session JS anchor not found")
    src = src.replace(anchor, helper + anchor)

oldtitle = "  document.title = " + chr(96) + "▶ " + chr(36) + "{song.title} — DARKSYS" + chr(96) + ";\n"
if oldtitle in src:
    src = src.replace(oldtitle, "  document.title = '▶ ' + song.title + ' — DARKSYS';\n  notifyNativePlayback(song, !aud.paused);\n")
src = src.replace(
"  if ('mediaSession' in navigator) navigator.mediaSession.playbackState = playing ? 'playing' : 'paused';\n",
"  if ('mediaSession' in navigator) navigator.mediaSession.playbackState = playing ? 'playing' : 'paused';\n  if (Q[idx]) notifyNativePlayback(Q[idx], playing);\n")
APP.write_text(src, encoding="utf-8")
print("Native Android MediaSession and lock-screen media notification added.")
