package com.sjp.entertainment

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/**
 * Checks the public SJP Technologies update manifest.
 * The check is best-effort: network failures never block app startup.
 */
object AppUpdateChecker {
    private const val MANIFEST_URL = "https://sjp-technologies.github.io/app-updates/manifest.json"

    fun check(activity: Activity, appKey: String) {
        // Debug builds have a different application ID and signing identity; never offer a Release APK to them.
        if (activity.packageName.endsWith(".debug")) return
        Thread {
            var connection: HttpURLConnection? = null
            try {
                connection = (URL(MANIFEST_URL).openConnection() as HttpURLConnection).apply {
                    requestMethod = "GET"
                    connectTimeout = 7000
                    readTimeout = 7000
                    setRequestProperty("Accept", "application/json")
                    setRequestProperty("Cache-Control", "no-cache")
                }
                if (connection.responseCode !in 200..299) return@Thread
                val body = connection.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
                val app = JSONObject(body).getJSONObject("apps").getJSONObject(appKey)
                val latestCode = app.optInt("latestVersionCode", 0)
                val minimumCode = app.optInt("minimumSupportedVersionCode", 0)
                val apkUrl = app.optString("apkUrl")
                val releaseNotes = app.optString("releaseNotes", "নতুন সংস্করণ পাওয়া যাচ্ছে।")
                val redirectUrl = app.optString("redirectUrl")
                val currentCode = if (Build.VERSION.SDK_INT >= 28) {
                    activity.packageManager.getPackageInfo(activity.packageName, 0).longVersionCode.toInt()
                } else {
                    @Suppress("DEPRECATION")
                    activity.packageManager.getPackageInfo(activity.packageName, 0).versionCode
                }
                val forced = minimumCode > 0 && currentCode < minimumCode
                if ((latestCode > currentCode || forced) && apkUrl.startsWith("https://")) {
                    Handler(Looper.getMainLooper()).post {
                        if (activity.isFinishing || activity.isDestroyed) return@post
                        val builder = AlertDialog.Builder(activity)
                            .setTitle(if (forced) "অ্যাপ আপডেট করা বাধ্যতামূলক" else "নতুন আপডেট পাওয়া গেছে")
                            .setMessage(releaseNotes)
                            .setPositiveButton("এখনই আপডেট করুন") { _, _ ->
                                try {
                                    activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(apkUrl)))
                                } catch (_: Exception) { }
                            }
                        if (!forced) {
                            builder.setNegativeButton("পরে") { dialog, _ -> dialog.dismiss() }
                            if (redirectUrl.startsWith("https://")) {
                                builder.setNeutralButton("ওয়েবসাইট") { _, _ ->
                                    activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(redirectUrl)))
                                }
                            }
                        } else {
                            builder.setCancelable(false)
                        }
                        builder.show()
                    }
                }
            } catch (_: Exception) {
                // Keep the app usable if the update service is temporarily unavailable.
            } finally {
                connection?.disconnect()
            }
        }.start()
    }
}
