package com.guanlan.railnav;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Looper;
import android.view.KeyEvent;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.GeolocationPermissions;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.Locale;

/**
 * 铁路导航 Android 原生外壳。
 *
 * 定位走系统 LocationManager（GPS + 网络定位），和百度/高德地图 App 同一套系统接口：
 *   - 运行时申请精确定位权限；
 *   - 约 1 秒一次回调，把经纬度、精度、GPS 速度（Location.getSpeed，m/s，高铁的速度
 *     就是 GPS 模块直接测出来的多普勒速度）通过 evaluateJavascript 推给页面
 *     window.__nativeLoc(...)，页面里的 native_bridge.js 再喂给原有导航逻辑；
 *   - 页面点“开始导航”时起前台服务（通知栏常驻）+ 屏幕常亮，结束后停掉。
 */
public class MainActivity extends Activity {

    private static final int REQ_PERM = 41;

    private WebView web;
    private LocationManager lm;
    private boolean locating = false;
    private boolean autoCentered = false;
    private boolean navMode = false;

    private final LocationListener listener = new LocationListener() {
        @Override public void onLocationChanged(Location loc) { deliver(loc); }
        @Override public void onStatusChanged(String provider, int status, Bundle extras) { }
        @Override public void onProviderEnabled(String provider) { }
        @Override public void onProviderDisabled(String provider) { }
    };

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setStatusBarColor(Color.parseColor("#0b1220"));
        getWindow().setNavigationBarColor(Color.parseColor("#0b1220"));

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#e9eef5"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setLoadsImagesAutomatically(true);
        s.setTextZoom(100);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        web.addJavascriptInterface(new NavBridge(), "AndroidNav");
        web.setWebViewClient(new WebViewClient());
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback callback) {
                callback.invoke(origin, true, false);
            }
        });
        setContentView(web, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        web.loadUrl("file:///android_asset/index.html");

        lm = (LocationManager) getSystemService(Context.LOCATION_SERVICE);
        askPermissions();
    }

    /** 页面（native_bridge.js）开始/结束导航时调用 */
    public class NavBridge {
        @JavascriptInterface
        public void setNavigating(final boolean on) {
            runOnUiThread(new Runnable() {
                @Override public void run() { setNavMode(on); }
            });
        }
    }

    private boolean hasLocationPermission() {
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
            || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    private void askPermissions() {
        if (hasLocationPermission()) { startLocating(); return; }
        ArrayList<String> req = new ArrayList<>();
        req.add(Manifest.permission.ACCESS_FINE_LOCATION);
        req.add(Manifest.permission.ACCESS_COARSE_LOCATION);
        if (Build.VERSION.SDK_INT >= 33) req.add(Manifest.permission.POST_NOTIFICATIONS);
        requestPermissions(req.toArray(new String[0]), REQ_PERM);
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] results) {
        super.onRequestPermissionsResult(code, perms, results);
        if (code != REQ_PERM) return;
        if (hasLocationPermission()) {
            startLocating();
            if (navMode) setNavMode(true);
        } else {
            Toast.makeText(this, "未授予定位权限：只能查看线路，无法实时定位和测速", Toast.LENGTH_LONG).show();
        }
    }

    private void startLocating() {
        if (locating || lm == null) return;
        locating = true;
        boolean gpsOn = false, netOn = false;
        try { gpsOn = lm.isProviderEnabled(LocationManager.GPS_PROVIDER); } catch (Exception ignored) { }
        try { netOn = lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER); } catch (Exception ignored) { }
        if (!gpsOn && !netOn) {
            Toast.makeText(this, "系统定位服务未开启，请在系统设置里打开“位置信息”", Toast.LENGTH_LONG).show();
        }
        /* GPS 卫星定位：经纬度、精度和 GPS 测速都来自这里 */
        if (gpsOn) {
            try {
                lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1000L, 0f, listener, Looper.getMainLooper());
            } catch (Exception ignored) { }
        }
        /* 网络定位（基站/WiFi）：冷启动比 GPS 先出结果，先给个粗略位置，和地图 App 的做法一致 */
        if (netOn) {
            try {
                lm.requestLocationUpdates(LocationManager.NETWORK_PROVIDER, 1000L, 0f, listener, Looper.getMainLooper());
            } catch (Exception ignored) { }
        }
        /* 1 分钟内的已知位置先顶一下，首屏不用干等搜星 */
        try {
            Location last = null;
            if (gpsOn) last = lm.getLastKnownLocation(LocationManager.GPS_PROVIDER);
            if (netOn) {
                Location n = lm.getLastKnownLocation(LocationManager.NETWORK_PROVIDER);
                if (n != null && (last == null || n.getTime() > last.getTime())) last = n;
            }
            if (last != null && System.currentTimeMillis() - last.getTime() < 60000L) deliver(last);
        } catch (Exception ignored) { }
    }

    private void deliver(final Location loc) {
        WebView w = web;
        if (w == null || loc == null) return;
        double lat = loc.getLatitude(), lng = loc.getLongitude();
        if (Double.isNaN(lat) || Double.isNaN(lng) || Double.isInfinite(lat) || Double.isInfinite(lng)) return;
        double acc = loc.hasAccuracy() ? loc.getAccuracy() : 0;
        double spd = -1;    /* -1 表示这次定位没有速度，页面会按相邻两点自己差分 */
        if (loc.hasSpeed()) {
            float v = loc.getSpeed();
            if (v >= 0f && !Float.isNaN(v)) spd = v;
        }
        long t = loc.getTime() > 0 ? loc.getTime() : System.currentTimeMillis();
        String js = String.format(Locale.US,
                "window.__nativeLoc&&window.__nativeLoc(%.7f,%.7f,%.1f,%.3f,%d);", lat, lng, acc, spd, t);
        w.evaluateJavascript(js, null);
        if (!autoCentered && acc > 0) {
            autoCentered = true;
            /* 首次拿到定位：像地图 App 那样打开就把视野落到当前位置（复用页面自己的 locate） */
            w.evaluateJavascript("try{window.__rail&&window.__rail.locate(true)}catch(e){}", null);
        }
    }

    private void setNavMode(boolean on) {
        navMode = on;
        if (on) {
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            if (hasLocationPermission()) NavLocService.start(this);
        } else {
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            NavLocService.stop(this);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (hasLocationPermission()) startLocating();
    }

    @Override
    protected void onDestroy() {
        try { if (lm != null) lm.removeUpdates(listener); } catch (Exception ignored) { }
        NavLocService.stop(this);
        if (web != null) { web.destroy(); web = null; }
        super.onDestroy();
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && web != null && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }
}
