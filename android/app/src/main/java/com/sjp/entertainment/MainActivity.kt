package com.sjp.entertainment

import android.annotation.SuppressLint
import android.app.Activity
import android.os.Bundle
import android.view.KeyEvent
import android.view.View
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast

class MainActivity : Activity() {
    private lateinit var webView: WebView
    private val homeUrl = "https://sjpentertainment.github.io/"

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        configurePushNotifications()
        val updateKey = if (packageName.contains(".tv")) "sjp_entertainment_tv" else "sjp_entertainment_mobile"
        AppUpdateChecker.check(this, updateKey)
        window.statusBarColor = android.graphics.Color.rgb(245, 248, 252)
        window.navigationBarColor = android.graphics.Color.rgb(16, 21, 34)

        webView = WebView(this).apply {
            setBackgroundColor(android.graphics.Color.rgb(9, 13, 27))
            isFocusable = true
            isFocusableInTouchMode = true
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.mediaPlaybackRequiresUserGesture = false
            settings.javaScriptCanOpenWindowsAutomatically = true
            settings.setSupportMultipleWindows(false)
            settings.loadsImagesAutomatically = true
            settings.useWideViewPort = true
            settings.loadWithOverviewMode = false
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            webChromeClient = WebChromeClient()
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                    val host = request.url.host ?: return true
                    return !(host == "sjpentertainment.github.io" || host.endsWith(".youtube.com") ||
                        host == "youtu.be" || host.endsWith(".googlevideo.com") ||
                        host.endsWith(".ytimg.com") || host.endsWith(".gstatic.com") ||
                        host.endsWith(".googleapis.com"))
                }
                override fun onPageFinished(view: WebView, url: String) {
                    super.onPageFinished(view, url)
                    view.requestFocus(View.FOCUS_DOWN)
                }
            }
        }
        setContentView(webView)
        webView.loadUrl(homeUrl)
    }

    private fun configurePushNotifications() {
        val topic = "app_" + packageName.replace('.', '_')
        com.google.firebase.messaging.FirebaseMessaging.getInstance().subscribeToTopic(topic)
        if (android.os.Build.VERSION.SDK_INT >= 33 &&
            !packageName.contains(".tv.") &&
            checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED
        ) {
            requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 9001)
        }
    }

    override fun onBackPressed() {
        if (::webView.isInitialized && webView.canGoBack()) webView.goBack()
        else super.onBackPressed()
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        if (keyCode == KeyEvent.KEYCODE_BACK && ::webView.isInitialized && webView.canGoBack()) {
            webView.goBack()
            return true
        }
        return super.onKeyDown(keyCode, event)
    }

    override fun onDestroy() {
        if (::webView.isInitialized) {
            webView.stopLoading()
            webView.destroy()
        }
        super.onDestroy()
    }
}
