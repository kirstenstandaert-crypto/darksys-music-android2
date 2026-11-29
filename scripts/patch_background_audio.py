from pathlib import Path

root = Path("DARKSYS_MUSIC_Android")
java = root / "app/src/main/java/com/darksys/music/MainActivity.java"
app = root / "app/src/main/python/app.py"
manifest = root / "app/src/main/AndroidManifest.xml"

j = java.read_text(encoding="utf-8")
if "import android.os.SystemClock;" not in j:
    j = j.replace("import android.os.Looper;", "import android.os.Looper;\nimport android.os.SystemClock;")

# Native media position: Android uses this to draw the lock-screen progress bar.
j = j.replace(
'''            @Override public void onStop() { dispatchToPlayer("togglePlay()"); }''',
'''            @Override public void onStop() { dispatchToPlayer("togglePlay()"); }
            @Override public void onSeekTo(long pos) { dispatchToPlayer("seekToPosition(" + (pos / 1000.0) + ")"); }'''
)

anchor = '''                refreshMediaNotification();
            });
        }
    }

    private void loadArtwork(String uri) {'''
replacement = '''                if (playing) startPlaybackService(); else stopPlaybackService();
                refreshMediaNotification();
            });
        }

        @JavascriptInterface
        public void updateProgress(double positionSeconds, double durationSeconds, boolean playing, float speed) {
            if (mediaSession == null) return;
            long duration = Double.isFinite(durationSeconds) && durationSeconds > 0 ? (long)(durationSeconds * 1000) : 0;
            long position = Double.isFinite(positionSeconds) && positionSeconds >= 0 ? (long)(positionSeconds * 1000) : 0;
            MediaMetadata.Builder md = new MediaMetadata.Builder()
                .putString(MediaMetadata.METADATA_KEY_TITLE, currentTitle)
                .putString(MediaMetadata.METADATA_KEY_ARTIST, currentArtist)
                .putLong(MediaMetadata.METADATA_KEY_DURATION, duration);
            if (currentArtwork != null) md.putBitmap(MediaMetadata.METADATA_KEY_ART, currentArtwork);
            mediaSession.setMetadata(md.build());
            long actions = PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_PLAY_PAUSE |
                PlaybackState.ACTION_SKIP_TO_NEXT | PlaybackState.ACTION_SKIP_TO_PREVIOUS |
                PlaybackState.ACTION_STOP | PlaybackState.ACTION_SEEK_TO;
            mediaSession.setPlaybackState(new PlaybackState.Builder().setActions(actions)
                .setState(playing ? PlaybackState.STATE_PLAYING : PlaybackState.STATE_PAUSED,
                    position, playing ? Math.max(0.1f, speed) : 0f, SystemClock.elapsedRealtime()).build());
        }
    }

    private void startPlaybackService() {
        Intent i = new Intent(this, PlaybackService.class).setAction(PlaybackService.ACTION_START);
        if (mediaSession != null) i.putExtra("media_session_token", mediaSession.getSessionToken());
        i.putExtra("track_title", currentTitle);
        i.putExtra("track_artist", currentArtist);
        if (Build.VERSION.SDK_INT >= 26) startForegroundService(i); else startService(i);
    }

    private void stopPlaybackService() {
        Intent i = new Intent(this, PlaybackService.class).setAction(PlaybackService.ACTION_STOP);
        startService(i);
    }

    private void loadArtwork(String uri) {'''
if "updateProgress(double positionSeconds" not in j:
    if anchor not in j: raise SystemExit("PlaybackBridge insertion point missing")
    j = j.replace(anchor, replacement)

java.write_text(j, encoding="utf-8")

service = r'''package com.darksys.music;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.PendingIntent;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

public class PlaybackService extends Service {
    static final String ACTION_START = "com.darksys.music.PLAYBACK_START";
    static final String ACTION_STOP = "com.darksys.music.PLAYBACK_STOP";
    private static final int NOTIFICATION_ID = 4102;
    private static final String CHANNEL_ID = "darksys_playback";
    private PowerManager.WakeLock wakeLock;

    @Override public void onCreate() {
        super.onCreate();
        PowerManager pm = (PowerManager)getSystemService(POWER_SERVICE);
        if (pm != null) {
            wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "DARKSYS:MUSIC_PLAYBACK");
            wakeLock.setReferenceCounted(false);
        }
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel channel = new NotificationChannel(CHANNEL_ID, "DARKSYS MUSIC", NotificationManager.IMPORTANCE_LOW);
            channel.setDescription("Arka planda müzik oynatma");
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(channel);
        }
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent == null ? ACTION_START : intent.getAction();
        if (ACTION_STOP.equals(action)) {
            if (wakeLock != null && wakeLock.isHeld()) wakeLock.release();
            stopForeground(false);
            stopSelf();
            return START_NOT_STICKY;
        }
        Notification.Builder builder = Build.VERSION.SDK_INT >= 26
            ? new Notification.Builder(this, CHANNEL_ID) : new Notification.Builder(this);
        Intent previous = new Intent(this, MainActivity.class).setAction("com.darksys.music.MEDIA_PREVIOUS").addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        Intent toggle = new Intent(this, MainActivity.class).setAction("com.darksys.music.MEDIA_TOGGLE").addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        Intent next = new Intent(this, MainActivity.class).setAction("com.darksys.music.MEDIA_NEXT").addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int pendingFlags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= 23) pendingFlags |= PendingIntent.FLAG_IMMUTABLE;
        Notification.Action prevAction = new Notification.Action.Builder(android.R.drawable.ic_media_previous, "Previous", PendingIntent.getActivity(this, 5101, previous, pendingFlags)).build();
        Notification.Action toggleAction = new Notification.Action.Builder(android.R.drawable.ic_media_pause, "Play/Pause", PendingIntent.getActivity(this, 5102, toggle, pendingFlags)).build();
        Notification.Action nextAction = new Notification.Action.Builder(android.R.drawable.ic_media_next, "Next", PendingIntent.getActivity(this, 5103, next, pendingFlags)).build();
        android.media.session.MediaSession.Token token = intent == null ? null : (android.media.session.MediaSession.Token) intent.getParcelableExtra("media_session_token");
        Notification.MediaStyle mediaStyle = new Notification.MediaStyle().setShowActionsInCompactView(0, 1, 2);
        if (token != null) mediaStyle.setMediaSession(token);
        Notification notification = builder.setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle(intent == null || intent.getStringExtra("track_title") == null ? "DARKSYS MUSIC" : intent.getStringExtra("track_title")).setContentText(intent == null || intent.getStringExtra("track_artist") == null ? "Music playing" : intent.getStringExtra("track_artist"))
            .setCategory(Notification.CATEGORY_TRANSPORT).setOngoing(true)
            .setVisibility(Notification.VISIBILITY_PUBLIC)
            .addAction(prevAction).addAction(toggleAction).addAction(nextAction)
            .setStyle(mediaStyle).build();
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(NOTIFICATION_ID, notification,
                android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
        } else {
            startForeground(NOTIFICATION_ID, notification);
        }
        if (wakeLock != null && !wakeLock.isHeld()) wakeLock.acquire(6L * 60L * 60L * 1000L);
        return START_STICKY;
    }

    @Override public void onDestroy() {
        if (wakeLock != null && wakeLock.isHeld()) wakeLock.release();
        super.onDestroy();
    }
    @Override public IBinder onBind(Intent intent) { return null; }
}
'''
service_path = java.parent / "PlaybackService.java"
if not service_path.exists():
    service_path.write_text(service, encoding="utf-8")

m = manifest.read_text(encoding="utf-8")
for perm in ("android.permission.FOREGROUND_SERVICE", "android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK", "android.permission.WAKE_LOCK"):
    line = f'    <uses-permission android:name="{perm}" />\n'
    if perm not in m:
        m = m.replace('    <uses-permission android:name="android.permission.INTERNET" />\n',
                      '    <uses-permission android:name="android.permission.INTERNET" />\n' + line)
decl = '''        <service
            android:name=".PlaybackService"
            android:exported="false"
            android:foregroundServiceType="mediaPlayback" />
'''
if 'android:name=".PlaybackService"' not in m:
    m = m.replace('        <activity\n', decl + '        <activity\n')
manifest.write_text(m, encoding="utf-8")

src = app.read_text(encoding="utf-8")
if "function seekToPosition(seconds)" not in src:
    pos_anchor = '''function syncPos() {
  if (!('mediaSession' in navigator)) return;
  if (!aud.duration || isNaN(aud.duration) || !isFinite(aud.duration)) return;
  try {
    navigator.mediaSession.setPositionState({
      duration: aud.duration,
      playbackRate: aud.playbackRate || 1,
      position: Math.max(0, Math.min(aud.currentTime, aud.duration))
    });
  } catch(_) {}
}
'''
    if pos_anchor not in src: raise SystemExit("syncPos function not found")
    src = src.replace(pos_anchor, pos_anchor + '''function seekToPosition(seconds) {
  if (!Number.isFinite(seconds) || !aud.duration || !isFinite(aud.duration)) return;
  aud.currentTime = Math.max(0, Math.min(seconds, aud.duration));
  syncPos();
}
''')

if "let _lastNativeProgressTick = 0;" not in src:
    src = src.replace("let _lastUiTick = 0;", "let _lastUiTick = 0;\nlet _lastNativeProgressTick = 0;")
tick_anchor = '''  const now = performance.now();
  if (now - _lastUiTick < 500) return;
  _lastUiTick = now;
'''
tick_repl = '''  const now = performance.now();
  if (now - _lastNativeProgressTick >= 1000) {
    _lastNativeProgressTick = now;
    try {
      if (window.DarksysBridge) window.DarksysBridge.updateProgress(
        aud.currentTime, aud.duration, !aud.paused, aud.playbackRate || 1
      );
    } catch(e) {}
  }
  if (now - _lastUiTick < 500) return;
  _lastUiTick = now;
'''
if "updateProgress(" not in src:
    if tick_anchor not in src: raise SystemExit("timeupdate tick insertion point missing")
    src = src.replace(tick_anchor, tick_repl)
app.write_text(src, encoding="utf-8")
print("Background playback service and native progress updates added.")
