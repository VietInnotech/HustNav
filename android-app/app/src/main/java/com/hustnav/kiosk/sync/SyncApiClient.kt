package com.hustnav.kiosk.sync

import com.hustnav.kiosk.data.model.SyncManifest
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import org.json.JSONObject
import java.io.File
import java.io.IOException

class SyncApiClient(
    private val baseUrl: String,
    private val http: OkHttpClient = OkHttpClient(),
) {
    data class LatestResponse(
        val statusCode: Int,
        val etag: String?,
        val manifest: SyncManifest?,
    )

    fun fetchLatest(ifNoneMatch: String?): LatestResponse {
        val requestBuilder = Request.Builder()
            .url("${baseUrl.trimEnd('/')}/sync/latest")
            .get()
        if (!ifNoneMatch.isNullOrBlank()) {
            requestBuilder.header("If-None-Match", ifNoneMatch)
        }

        http.newCall(requestBuilder.build()).execute().use { response ->
            val etag = response.header("ETag")
            if (response.code == 304) {
                return LatestResponse(statusCode = 304, etag = etag, manifest = null)
            }
            if (!response.isSuccessful) {
                throw IOException("Sync latest failed: HTTP ${response.code}")
            }
            val body = response.body?.string().orEmpty()
            val json = JSONObject(body)
            return LatestResponse(
                statusCode = response.code,
                etag = etag,
                manifest = SyncManifest(
                    version = json.getString("version"),
                    checksum = json.getString("checksum"),
                    packageUrl = json.getString("package_url"),
                    packageChecksum = json.getString("package_checksum"),
                    packageSize = json.getLong("package_size"),
                ),
            )
        }
    }

    fun downloadPackage(pathOrUrl: String, output: File) {
        output.parentFile?.mkdirs()
        val resolved = if (pathOrUrl.startsWith("http://") || pathOrUrl.startsWith("https://")) {
            pathOrUrl
        } else {
            "${baseUrl.trimEnd('/')}/${pathOrUrl.trimStart('/')}"
        }
        val request = Request.Builder().url(resolved).get().build()
        http.newCall(request).execute().use { response ->
            ensureSuccessful(response, "Download package failed")
            val body = response.body ?: throw IOException("Download package failed: empty body")
            output.outputStream().use { sink ->
                body.byteStream().copyTo(sink)
            }
        }
    }

    private fun ensureSuccessful(response: Response, prefix: String) {
        if (!response.isSuccessful) {
            throw IOException("$prefix: HTTP ${response.code}")
        }
    }
}

