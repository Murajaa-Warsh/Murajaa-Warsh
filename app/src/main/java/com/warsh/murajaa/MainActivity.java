package com.warsh.murajaa;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.view.View;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;

/**
 * The whole mushaf page lives in assets/ (index.html, warsh-data.json, warsh.ttf) and is shown
 * in a WebView. The page is served from a reserved https host so that it can fetch its own files.
 * Listening uses the phone's speech recognizer (Google), which needs mobile data or Wi-Fi.
 * The recognizer stops after each pause, so it is restarted until the user presses stop.
 */
public class MainActivity extends Activity {

    private static final String HOST = "appassets.androidplatform.net";
    private static final String LANGUAGE = "ar-SA";
    private static final int REQ_MIC = 1;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private WebView web;
    private SpeechRecognizer rec;
    private boolean wanted = false;
    private boolean announced = false;
    private int failures = 0;
    private String lastPartial = "";

    private final Runnable beginTask = this::begin;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(0xFFFFFFFF);
        setContentView(web);
        applyBars(false);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setSupportZoom(false);

        web.addJavascriptInterface(new Bridge(), "Android");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri u = request.getUrl();
                if (!HOST.equals(u.getHost())) return null;
                String path = u.getPath() == null ? "" : u.getPath();
                if (path.startsWith("/")) path = path.substring(1);
                if (path.isEmpty()) path = "index.html";
                Map<String, String> headers = new HashMap<>();
                headers.put("Cache-Control", "no-cache");
                try {
                    InputStream in = getAssets().open(path);
                    return new WebResourceResponse(mime(path), "utf-8", 200, "OK", headers, in);
                } catch (IOException e) {
                    return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", headers, null);
                }
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri u = request.getUrl();
                if (HOST.equals(u.getHost())) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, u));
                } catch (Exception ignored) {
                }
                return true;
            }
        });
        web.loadUrl("https://" + HOST + "/index.html");
    }

    private static String mime(String path) {
        if (path.endsWith(".html")) return "text/html";
        if (path.endsWith(".json")) return "application/json";
        if (path.endsWith(".ttf")) return "font/ttf";
        if (path.endsWith(".js")) return "text/javascript";
        if (path.endsWith(".css")) return "text/css";
        if (path.endsWith(".png")) return "image/png";
        if (path.endsWith(".svg")) return "image/svg+xml";
        return "application/octet-stream";
    }

    /** Methods the page calls as window.Android.*; they run off the main thread. */
    private class Bridge {
        @JavascriptInterface
        public boolean isAvailable() {
            return SpeechRecognizer.isRecognitionAvailable(MainActivity.this);
        }

        @JavascriptInterface
        public void startListening() {
            ui.post(MainActivity.this::requestStart);
        }

        @JavascriptInterface
        public void stopListening() {
            ui.post(() -> stopAll("stopped"));
        }

        @JavascriptInterface
        public void setDark(boolean dark) {
            ui.post(() -> applyBars(dark));
        }
    }

    /** Status and navigation bars follow the page: white with dark icons, or black with light icons. */
    @SuppressWarnings("deprecation")
    private void applyBars(boolean dark) {
        int color = dark ? 0xFF0D0D0D : 0xFFFFFFFF;
        getWindow().setStatusBarColor(color);
        getWindow().setNavigationBarColor(color);
        if (web != null) web.setBackgroundColor(color);
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController ic = getWindow().getInsetsController();
            if (ic != null) {
                int light = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                        | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                ic.setSystemBarsAppearance(dark ? 0 : light, light);
            }
        } else {
            View d = getWindow().getDecorView();
            int light = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            int flags = d.getSystemUiVisibility();
            d.setSystemUiVisibility(dark ? (flags & ~light) : (flags | light));
        }
    }

    /** Back closes the settings drawer first; otherwise it leaves the app. */
    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (web == null) {
            finish();
            return;
        }
        web.evaluateJavascript("(window.__back && window.__back()) ? 'y' : 'n'", v -> {
            if (!"\"y\"".equals(v)) finish();
        });
    }

    private void requestStart() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_MIC);
            return;
        }
        if (wanted) return;
        wanted = true;
        announced = false;
        failures = 0;
        lastPartial = "";
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        send("state", "starting", null);
        begin();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode != REQ_MIC) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) requestStart();
        else send("state", "idle", "not_granted");
    }

    private void begin() {
        if (!wanted) return;
        if (rec == null) {
            rec = SpeechRecognizer.createSpeechRecognizer(this);
            rec.setRecognitionListener(listener);
        }
        Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, LANGUAGE);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, LANGUAGE);
        i.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
        i.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
        i.putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, getPackageName());
        i.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 3000L);
        i.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 2500L);
        try {
            rec.startListening(i);
        } catch (Exception e) {
            stopAll("upstream_error");
        }
    }

    private void again(long delayMs) {
        ui.removeCallbacks(beginTask);
        if (wanted) ui.postDelayed(beginTask, delayMs);
    }

    /** A phrase that ended without a final result still counts: send its last guess as final. */
    private void flush() {
        if (!lastPartial.isEmpty()) {
            send("final", lastPartial, null);
            lastPartial = "";
        }
    }

    private void stopAll(String reason) {
        boolean was = wanted;
        wanted = false;
        ui.removeCallbacks(beginTask);
        if (rec != null) {
            try {
                rec.cancel();
            } catch (Exception ignored) {
            }
        }
        flush();
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (was || !"stopped".equals(reason)) send("state", "idle", reason);
    }

    private static String first(Bundle b) {
        if (b == null) return "";
        ArrayList<String> r = b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        if (r == null || r.isEmpty() || r.get(0) == null) return "";
        return r.get(0).trim();
    }

    private final RecognitionListener listener = new RecognitionListener() {
        @Override
        public void onReadyForSpeech(Bundle params) {
            if (!announced) {
                announced = true;
                send("state", "listening", null);
            }
        }

        @Override
        public void onBeginningOfSpeech() {
        }

        @Override
        public void onRmsChanged(float rmsdB) {
        }

        @Override
        public void onBufferReceived(byte[] buffer) {
        }

        @Override
        public void onEndOfSpeech() {
        }

        @Override
        public void onError(int error) {
            if (!wanted) return;
            flush();
            switch (error) {
                case SpeechRecognizer.ERROR_NO_MATCH:
                case SpeechRecognizer.ERROR_SPEECH_TIMEOUT:
                    failures = 0;
                    again(50);
                    break;
                case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS:
                    stopAll("not_granted");
                    break;
                case SpeechRecognizer.ERROR_NETWORK:
                case SpeechRecognizer.ERROR_NETWORK_TIMEOUT:
                    stopAll("network");
                    break;
                case 12: // ERROR_LANGUAGE_NOT_SUPPORTED (Android 12+)
                case 13: // ERROR_LANGUAGE_UNAVAILABLE (Android 12+)
                    stopAll("unavailable");
                    break;
                case SpeechRecognizer.ERROR_RECOGNIZER_BUSY:
                    if (++failures > 6) {
                        stopAll("upstream_error");
                    } else {
                        try {
                            rec.cancel();
                        } catch (Exception ignored) {
                        }
                        again(400);
                    }
                    break;
                default:
                    if (++failures > 6) stopAll("upstream_error");
                    else again(300);
            }
        }

        @Override
        public void onResults(Bundle results) {
            String t = first(results);
            if (t.isEmpty()) {
                flush();
            } else {
                lastPartial = "";
                send("final", t, null);
            }
            failures = 0;
            again(50);
        }

        @Override
        public void onPartialResults(Bundle partialResults) {
            String t = first(partialResults);
            if (t.isEmpty()) return;
            failures = 0;
            lastPartial = t;
            send("partial", t, null);
        }

        @Override
        public void onEvent(int eventType, Bundle params) {
        }
    };

    /** Calls window.__speech.<fn>(a, b) in the page. */
    private void send(String fn, String a, String b) {
        final String code = "window.__speech && window.__speech." + fn + "("
                + JSONObject.quote(a) + "," + (b == null ? "null" : JSONObject.quote(b)) + ")";
        ui.post(() -> {
            if (web != null) web.evaluateJavascript(code, null);
        });
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (wanted) stopAll("hidden");
    }

    @Override
    protected void onDestroy() {
        wanted = false;
        ui.removeCallbacks(beginTask);
        if (rec != null) {
            rec.destroy();
            rec = null;
        }
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
