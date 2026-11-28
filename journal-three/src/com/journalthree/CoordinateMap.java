package com.journalthree;

import android.app.Activity;
import android.os.Handler;
import android.os.Looper;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.view.ViewGroup;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import org.json.JSONException;
import org.json.JSONTokener;

import java.util.function.Consumer;

final class CoordinateMap {
    private static final String COPYRIGHT = "https://www.openstreetmap.org/copyright";

    private CoordinateMap() {}

    static void show(Activity activity, Coordinates initial, Consumer<Coordinates> picked) {
        WebView map = new WebView(activity);
        map.setContentDescription("坐标地图");
        map.getSettings().setJavaScriptEnabled(true);
        map.getSettings().setAllowFileAccess(false);
        map.getSettings().setAllowContentAccess(false);
        map.getSettings().setUserAgentString(
            "JournalThree/0.3.6 (+https://github.com/ZhouAndrew/LauncherOnOS)");
        map.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (COPYRIGHT.equals(request.getUrl().toString())) {
                    try {
                        activity.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(COPYRIGHT)));
                    } catch (ActivityNotFoundException ignored) {}
                }
                return true;
            }
        });

        FrameLayout content = new FrameLayout(activity);
        int height = Math.round(activity.getResources().getDisplayMetrics().heightPixels * 0.58f);
        content.addView(map, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, height));
        AlertDialog dialog = new AlertDialog.Builder(activity).setTitle("在地图上选点")
            .setView(content).setNegativeButton("取消", null).setPositiveButton("使用此位置", null).create();
        dialog.setOnDismissListener(unused -> {
            content.removeView(map);
            map.destroy();
        });
        dialog.show();
        android.widget.Button confirm = dialog.getButton(AlertDialog.BUTTON_POSITIVE);
        confirm.setEnabled(false);
        confirm.setOnClickListener(button ->
            map.evaluateJavascript("typeof selected === 'function' ? selected() : null", result -> {
                if (!dialog.isShowing()) return;
                try {
                    Object value = new JSONTokener(result == null ? "null" : result).nextValue();
                    Coordinates coordinates = value instanceof String ? Coordinates.parse((String) value) : null;
                    if (coordinates != null) {
                        dialog.dismiss();
                        picked.accept(coordinates);
                    }
                } catch (JSONException ignored) {}
            }));
        String html = PAGE.replace("LATITUDE", Double.toString(initial == null ? 0 : initial.latitude))
            .replace("LONGITUDE", Double.toString(initial == null ? 0 : initial.longitude))
            .replace("ZOOM", initial == null ? "2" : "15");
        map.loadDataWithBaseURL("https://journalthree.invalid/", html, "text/html", "UTF-8", null);
        waitForMap(map, dialog, confirm, new Handler(Looper.getMainLooper()), 40);
    }

    private static void waitForMap(WebView view, AlertDialog dialog, android.widget.Button confirm,
                                   Handler handler, int attempts) {
        if (!dialog.isShowing()) return;
        view.evaluateJavascript("typeof selected === 'function' && typeof latitude === 'number'", ready -> {
            if (!dialog.isShowing()) return;
            if ("true".equals(ready)) {
                confirm.setEnabled(true);
            } else if (attempts > 0) {
                handler.postDelayed(() -> waitForMap(view, dialog, confirm, handler, attempts - 1), 150);
            } else {
                dialog.setTitle("地图初始化失败，请重试");
            }
        });
    }

    private static final String PAGE =
        "<!doctype html><html lang=\"zh\"><meta charset=\"utf-8\">\n" +
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1,user-scalable=no\">\n" +
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; img-src https://tile.openstreetmap.org; style-src 'unsafe-inline'; script-src 'unsafe-inline'\">\n" +
        "<style>\n" +
        "*{box-sizing:border-box}html,body,#map{margin:0;width:100%;height:100%;overflow:hidden}\n" +
        "#map{position:relative;touch-action:none;background:#e1e8dd;color:#183127;font:14px sans-serif}\n" +
        "#tiles{position:absolute;inset:0;pointer-events:none}img{position:absolute;width:256px;height:256px}\n" +
        "#pin{position:absolute;width:19px;height:19px;left:50%;top:50%;transform:translate(-50%,-50%);border:3px solid #aa2828;border-radius:50%;background:#fff;box-shadow:0 0 0 2px #fff}\n" +
        "#controls{position:absolute;top:9px;right:9px;display:grid;gap:3px}\n" +
        "button{font-size:24px;width:47px;height:44px;background:white;border:1px solid #859289;border-radius:5px}\n" +
        "#status{position:absolute;bottom:4px;left:4px;right:4px;font-size:11px;display:flex;flex-wrap:wrap;justify-content:space-between;gap:3px;pointer-events:none}\n" +
        "#status span{background:#fffffff0;padding:3px}#status a{pointer-events:auto;color:#213d36}\n" +
        "</style>\n" +
        "<div id=\"map\" aria-label=\"坐标地图\"><div id=\"tiles\"></div><div id=\"pin\"></div>\n" +
        "<div id=\"controls\"><button id=\"plus\" aria-label=\"放大\">+</button><button id=\"minus\" aria-label=\"缩小\">−</button></div>\n" +
        "<div id=\"status\"><span id=\"position\"></span><span id=\"offline\" hidden>底图暂不可用</span><span><a href=\"https://www.openstreetmap.org/copyright\">© OpenStreetMap contributors</a></span></div></div>\n" +
        "<script>\n" +
        "const map = document.querySelector('#map'), tiles = document.querySelector('#tiles');\n" +
        "const position = document.querySelector('#position'), offline = document.querySelector('#offline');\n" +
        "let latitude = LATITUDE, longitude = LONGITUDE, zoom = ZOOM;\n" +
        "let size, x, y, gesture, scheduled = false;\n" +
        "const images = new Map();\n" +
        "function setCenter(lat, lon) {\n" +
        "  size = 256 * 2 ** zoom;\n" +
        "  x = (lon + 180) / 360 * size;\n" +
        "  const sin = Math.sin(Math.max(-85.051128, Math.min(85.051128, lat)) * Math.PI / 180);\n" +
        "  y = (.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)) * size;\n" +
        "}\n" +
        "function move(dx, dy) {\n" +
        "  x = ((x + dx) % size + size) % size;\n" +
        "  y = Math.max(0, Math.min(size, y + dy));\n" +
        "  longitude = x / size * 360 - 180;\n" +
        "  latitude = Math.atan(Math.sinh(Math.PI * (1 - 2 * y / size))) * 180 / Math.PI;\n" +
        "}\n" +
        "function selected() { return latitude.toFixed(6) + ',' + longitude.toFixed(6); }\n" +
        "function paint() {\n" +
        "  scheduled = false;\n" +
        "  position.textContent = selected();\n" +
        "  const left = x - map.clientWidth / 2, top = y - map.clientHeight / 2;\n" +
        "  const cols = 2 ** zoom, active = new Set();\n" +
        "  for (let row = Math.max(0, Math.floor(top / 256)); row < cols && row * 256 < top + map.clientHeight; row++) {\n" +
        "    for (let col = Math.floor(left / 256); col * 256 < left + map.clientWidth; col++) {\n" +
        "      const address = zoom + '/' + col + '/' + row;\n" +
        "      active.add(address);\n" +
        "      let image = images.get(address);\n" +
        "      if (!image) {\n" +
        "        image = document.createElement('img');\n" +
        "        image.alt = '';\n" +
        "        image.onerror = () => { if (image.isConnected) offline.hidden = false; };\n" +
        "        image.onload = () => { if (image.isConnected) offline.hidden = true; };\n" +
        "        image.src = 'https://tile.openstreetmap.org/' + zoom + '/' + ((col % cols + cols) % cols) + '/' + row + '.png';\n" +
        "        images.set(address, image);\n" +
        "        tiles.append(image);\n" +
        "      }\n" +
        "      image.style.left = (col * 256 - left) + 'px';\n" +
        "      image.style.top = (row * 256 - top) + 'px';\n" +
        "    }\n" +
        "  }\n" +
        "  for (const [address, image] of images) {\n" +
        "    if (!active.has(address)) { image.remove(); images.delete(address); }\n" +
        "  }\n" +
        "}\n" +
        "function redraw() { if (!scheduled) { scheduled = true; requestAnimationFrame(paint); } }\n" +
        "function changeZoom(delta) {\n" +
        "  zoom = Math.max(1, Math.min(19, zoom + delta));\n" +
        "  setCenter(latitude, longitude);\n" +
        "  redraw();\n" +
        "}\n" +
        "document.querySelector('#plus').onclick = () => changeZoom(1);\n" +
        "document.querySelector('#minus').onclick = () => changeZoom(-1);\n" +
        "map.addEventListener('pointerdown', event => {\n" +
        "  if (gesture || event.target.closest('button,a')) return;\n" +
        "  gesture = {id:event.pointerId, x:event.clientX, y:event.clientY, dx:0, dy:0};\n" +
        "  map.setPointerCapture(event.pointerId);\n" +
        "});\n" +
        "map.addEventListener('pointermove', event => {\n" +
        "  if (!gesture || gesture.id !== event.pointerId) return;\n" +
        "  const dx = event.clientX - gesture.x, dy = event.clientY - gesture.y;\n" +
        "  gesture.dx += Math.abs(dx); gesture.dy += Math.abs(dy);\n" +
        "  gesture.x = event.clientX; gesture.y = event.clientY;\n" +
        "  if (gesture.dx + gesture.dy > 5) { move(-dx, -dy); redraw(); }\n" +
        "});\n" +
        "map.addEventListener('pointerup', event => {\n" +
        "  if (!gesture || gesture.id !== event.pointerId) return;\n" +
        "  if (gesture.dx + gesture.dy <= 5) {\n" +
        "    move(event.clientX - map.clientWidth / 2, event.clientY - map.clientHeight / 2);\n" +
        "    redraw();\n" +
        "  }\n" +
        "  gesture = null;\n" +
        "});\n" +
        "map.addEventListener('pointercancel', () => { gesture = null; });\n" +
        "window.addEventListener('resize', redraw);\n" +
        "setCenter(latitude, longitude);\n" +
        "redraw();\n" +
        "</script></html>\n" +
        "\n";
}
