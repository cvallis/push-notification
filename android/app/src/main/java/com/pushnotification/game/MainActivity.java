package com.pushnotification.game;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.WindowManager;
import android.speech.tts.TextToSpeech;
import android.speech.tts.Voice;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.util.Locale;
import java.util.Set;

public class MainActivity extends Activity {
    private static final String START = "file:///android_asset/www/index.html";
    private WebView web;
    private TextToSpeech tts;
    private volatile boolean ttsReady;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable letSleep = () -> getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(0xFF17120F);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(true);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                if (req.getUrl().toString().startsWith("file:///android_asset/")) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, req.getUrl())); } catch (Exception ignored) { }
                return true;
            }
        });

        // SPITE's voice: the page calls window.AndroidTTS.speak(text)
        tts = new TextToSpeech(this, status -> {
            if (status == TextToSpeech.SUCCESS) {
                tts.setLanguage(Locale.US);
                tts.setPitch(0.6f);
                tts.setSpeechRate(1.05f);
                ttsReady = true;
            }
        });
        web.addJavascriptInterface(new SpiteVoice(), "AndroidTTS");
        web.addJavascriptInterface(new ScreenKeeper(), "AndroidScreen");
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        ui.postDelayed(letSleep, 300_000);

        if (state != null) web.restoreState(state);
        else web.loadUrl(START);
        immersive();
    }

    private class SpiteVoice {
        @JavascriptInterface
        public void speak(String text) {
            if (!ttsReady || text == null) return;
            String t = text.length() > 1000 ? text.substring(0, 1000) : text;
            tts.speak(t, TextToSpeech.QUEUE_FLUSH, null, "spite");
        }

        // SPITE's voices: the page passes the preset's pitch and speech rate
        @JavascriptInterface
        public void speakWith(String text, float pitch, float rate) {
            if (!ttsReady || text == null) return;
            tts.setPitch(Math.max(0.1f, Math.min(2f, pitch)));
            tts.setSpeechRate(Math.max(0.5f, Math.min(2f, rate)));
            speak(text);
        }

        // Same, plus "male" or "female": picks a matching installed English voice when the phone has one
        @JavascriptInterface
        public void speakAs(String text, float pitch, float rate, String gender) {
            if (!ttsReady || text == null) return;
            pickVoice("female".equals(gender));
            speakWith(text, pitch, rate);
        }

        // Same, plus an accent like "en-GB": prefers an installed voice in that accent and gender
        @JavascriptInterface
        public void speakVoice(String text, float pitch, float rate, String gender, String lang) {
            if (!ttsReady || text == null) return;
            pickVoice("female".equals(gender), lang);
            speakWith(text, pitch, rate);
        }

        // Name of the phone voice in use, shown in the Voice Lab
        @JavascriptInterface
        public String voiceName() {
            return lastVoice == null ? "" : lastVoice.getName();
        }

        @JavascriptInterface
        public void stop() {
            if (ttsReady) tts.stop();
        }
    }

    // Google's offline English voices are named like en-us-x-iom-local; these codes are the male and female ones.
    private static final String[] MALE = {"iom", "iol", "tpd", "tpc", "rjs", "gbd", "gbb", "iog", "aub", "aud", "end", "ahp"};
    private static final String[] FEMALE = {"sfg", "iob", "tpf", "gba", "gbc", "gbg", "ioc", "aua", "auc", "ena", "cxx"};
    private Voice lastVoice;

    private void pickVoice(boolean female) { pickVoice(female, null); }

    // lang like "en-GB". Tries: that accent + gender, then that accent, then gender in any English accent.
    private void pickVoice(boolean female, String lang) {
        try {
            Set<Voice> voices = tts.getVoices();
            if (voices == null) return;
            String want = lang == null ? null : lang.toLowerCase(Locale.US).replace('_', '-');
            Voice best = null;
            if (want != null) best = find(voices, female, want);
            if (best == null && want != null) {
                for (Voice v : voices) {
                    if (!v.isNetworkConnectionRequired() && v.getName().toLowerCase(Locale.US).startsWith(want)) { best = v; break; }
                }
            }
            if (best == null) best = find(voices, female, "en");
            if (best != null && !best.equals(lastVoice)) { tts.setVoice(best); lastVoice = best; }
        } catch (Exception ignored) {
            // keep whatever voice the phone uses
        }
    }

    private Voice find(Set<Voice> voices, boolean female, String prefix) {
        for (String code : female ? FEMALE : MALE) {
            for (Voice v : voices) {
                String n = v.getName().toLowerCase(Locale.US);
                if (n.startsWith(prefix) && n.contains("-x-" + code) && !v.isNetworkConnectionRequired()) return v;
            }
        }
        return null;
    }

    // Keeps the screen on while someone is playing; the page calls keepAwake(seconds) on every input.
    private class ScreenKeeper {
        @JavascriptInterface
        public void keepAwake(int seconds) {
            final long ms = Math.max(30, Math.min(seconds, 1800)) * 1000L;
            ui.post(() -> {
                getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                ui.removeCallbacks(letSleep);
                ui.postDelayed(letSleep, ms);
            });
        }
    }

    @SuppressWarnings("deprecation")
    private void immersive() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) immersive();
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    protected void onPause() {
        web.evaluateJavascript("window.dispatchEvent(new Event('apppause'))", null);
        if (ttsReady) tts.stop();
        web.onPause();
        web.pauseTimers();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.resumeTimers();
        web.onResume();
        web.evaluateJavascript("window.dispatchEvent(new Event('appresume'))", null);
    }

    @Override
    protected void onDestroy() {
        ui.removeCallbacks(letSleep);
        if (tts != null) tts.shutdown();
        web.destroy();
        super.onDestroy();
    }
}
