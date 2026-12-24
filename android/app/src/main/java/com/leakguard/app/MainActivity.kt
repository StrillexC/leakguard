package com.leakguard.app

import android.annotation.SuppressLint
import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

class MainActivity : Activity() {

    private lateinit var webView: WebView
    private val executor = Executors.newCachedThreadPool()

    @Suppress("DEPRECATION")
    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        try {
            window.statusBarColor = 0xFF070B14.toInt()
        } catch (_: Exception) {}

        webView = WebView(this)
        webView.setBackgroundColor(0xFF070B14.toInt())
        setContentView(webView)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
        }

        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val url = request?.url?.toString() ?: return false
                if (!url.startsWith("file:///android_asset/")) {
                    startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                    return true
                }
                return false
            }
        }

        webView.addJavascriptInterface(AndroidBridge(), "AndroidBridge")
        webView.loadUrl("file:///android_asset/index.html")
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }

    inner class AndroidBridge {

        @JavascriptInterface
        fun saveSession(mode: String, token: String, clientId: String) {
            getSharedPreferences("leakguard_prefs", Context.MODE_PRIVATE).edit()
                .putString("mode", mode)
                .putString("token", token)
                .putString("client_id", clientId)
                .apply()
        }

        @JavascriptInterface
        fun getSessionJson(): String {
            val prefs = getSharedPreferences("leakguard_prefs", Context.MODE_PRIVATE)
            return JSONObject()
                .put("mode", prefs.getString("mode", "") ?: "")
                .put("token", prefs.getString("token", "") ?: "")
                .put("client_id", prefs.getString("client_id", "") ?: "")
                .put("license", prefs.getString("license", "") ?: "")
                .put("plan", prefs.getString("plan", "free") ?: "free")
                .put("license_exp", prefs.getLong("license_exp", 0L))
                .toString()
        }

        @JavascriptInterface
        fun saveLicense(license: String, plan: String, exp: Long) {
            getSharedPreferences("leakguard_prefs", Context.MODE_PRIVATE).edit()
                .putString("license", license)
                .putString("plan", plan)
                .putLong("license_exp", exp)
                .apply()
        }

        @JavascriptInterface
        fun clearSession() {
            getSharedPreferences("leakguard_prefs", Context.MODE_PRIVATE).edit()
                .remove("mode")
                .remove("token")
                .apply()
        }

        @JavascriptInterface
        fun openExternalUrl(url: String) {
            if (url.startsWith("https://")) {
                runOnUiThread {
                    try {
                        startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                    } catch (_: Exception) {}
                }
            }
        }

        @JavascriptInterface
        fun copyText(text: String) {
            runOnUiThread {
                val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                cm.setPrimaryClip(ClipData.newPlainText("LeakGuard", text))
            }
        }

        @JavascriptInterface
        fun shareText(title: String, content: String) {
            runOnUiThread {
                val intent = Intent(Intent.ACTION_SEND).apply {
                    type = "text/plain"
                    putExtra(Intent.EXTRA_SUBJECT, title)
                    putExtra(Intent.EXTRA_TEXT, content)
                }
                startActivity(Intent.createChooser(intent, "Compartir reporte LeakGuard"))
            }
        }

        @JavascriptInterface
        fun httpRequest(reqId: String, method: String, urlStr: String, headersJson: String, body: String) {
            val licenseVerify = urlStr.startsWith("https://") && urlStr.endsWith("/license/verify")
            if (!urlStr.startsWith("https://api.github.com/") && !urlStr.startsWith("https://github.com/login/") && !licenseVerify) {
                dispatchCallback(reqId, 403, "{\"error\":\"Blocked URL\"}")
                return
            }
            executor.execute {
                var status = 500
                var respText = ""
                try {
                    val conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
                        requestMethod = method
                        connectTimeout = 12000
                        readTimeout = 12000
                        setRequestProperty("User-Agent", "LeakGuard-Android/1.0")
                        val hdrs = JSONObject(if (headersJson.isBlank()) "{}" else headersJson)
                        val keys = hdrs.keys()
                        while (keys.hasNext()) {
                            val k = keys.next()
                            setRequestProperty(k, hdrs.getString(k))
                        }
                        if (method == "POST" && body.isNotEmpty()) {
                            doOutput = true
                            OutputStreamWriter(outputStream, Charsets.UTF_8).use { it.write(body) }
                        }
                    }
                    status = conn.responseCode
                    val stream = if (status in 200..299) conn.inputStream else conn.errorStream
                    respText = if (stream != null) {
                        BufferedReader(InputStreamReader(stream, Charsets.UTF_8)).use { it.readText() }
                    } else ""
                } catch (e: Exception) {
                    respText = JSONObject().put("error", e.message ?: "Network error").toString()
                }
                dispatchCallback(reqId, status, respText)
            }
        }

        private fun dispatchCallback(reqId: String, status: Int, body: String) {
            val payload = JSONObject().put("status", status).put("body", body).toString()
            val js = "window.__onAndroidHttp(${JSONObject.quote(reqId)}, ${JSONObject.quote(payload)})"
            webView.post { webView.evaluateJavascript(js, null) }
        }
    }
}
