package com.hustnav.kiosk.sync

import android.content.Context
import com.hustnav.kiosk.BuildConfig
import com.hustnav.kiosk.data.model.SyncCheckResult
import com.hustnav.kiosk.data.model.SyncStatus
import com.hustnav.kiosk.data.storage.DatasetDirectories
import com.hustnav.kiosk.data.storage.KioskSqliteStore
import java.io.File
import java.io.FileOutputStream
import java.security.MessageDigest
import java.util.zip.ZipInputStream

class SyncManager(
    context: Context,
    private val directories: DatasetDirectories = DatasetDirectories(context),
    private val client: SyncApiClient = SyncApiClient(BuildConfig.SYNC_BASE_URL),
) {
    private val etagFile = File(context.filesDir, "datasets/pointers/latest_manifest_etag.txt")

    fun runSync(): SyncCheckResult {
        return try {
            val latest = client.fetchLatest(readEtag())
            if (latest.statusCode == 304) {
                return SyncCheckResult(
                    status = SyncStatus.UNCHANGED,
                    activeVersion = directories.activeVersion(),
                    message = "Dataset unchanged",
                )
            }

            val manifest = latest.manifest
                ?: return SyncCheckResult(
                    status = SyncStatus.FAILED,
                    activeVersion = directories.activeVersion(),
                    message = "Sync manifest missing",
                )

            val staged = directories.stagingDirectory(manifest.version)
            val zipFile = File(staged, "package.zip")
            client.downloadPackage(manifest.packageUrl, zipFile)

            val checksum = sha256(zipFile)
            if (!checksum.equals(manifest.packageChecksum, ignoreCase = true)) {
                return SyncCheckResult(
                    status = SyncStatus.FAILED,
                    activeVersion = directories.activeVersion(),
                    message = "Checksum mismatch for downloaded package",
                )
            }

            unzipSafely(zipFile, staged)
            val sqlite = File(staged, "kiosk.sqlite")
            if (!sqlite.isFile()) {
                return SyncCheckResult(
                    status = SyncStatus.FAILED,
                    activeVersion = directories.activeVersion(),
                    message = "Missing kiosk.sqlite after unzip",
                )
            }

            val integrityOk = KioskSqliteStore(staged).checkIntegrity()
            if (!integrityOk) {
                return SyncCheckResult(
                    status = SyncStatus.FAILED,
                    activeVersion = directories.activeVersion(),
                    message = "SQLite integrity check failed",
                )
            }

            directories.promoteStagedToVersion(staged, manifest.version)
            writeEtag(latest.etag)

            SyncCheckResult(
                status = SyncStatus.UPDATED,
                activeVersion = manifest.version,
                message = "Sync completed",
            )
        } catch (t: Throwable) {
            SyncCheckResult(
                status = SyncStatus.FAILED,
                activeVersion = directories.activeVersion(),
                message = "Sync failed: ${t.message ?: t.javaClass.simpleName}",
            )
        }
    }

    private fun readEtag(): String? {
        if (!etagFile.isFile()) return null
        return etagFile.readText().trim().ifBlank { null }
    }

    private fun writeEtag(value: String?) {
        if (value.isNullOrBlank()) return
        etagFile.parentFile?.mkdirs()
        etagFile.writeText(value)
    }

    private fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buf = ByteArray(DEFAULT_BUFFER_SIZE)
            while (true) {
                val read = input.read(buf)
                if (read <= 0) break
                digest.update(buf, 0, read)
            }
        }
        return digest.digest().joinToString("") { b -> "%02x".format(b) }
    }

    private fun unzipSafely(zipFile: File, outputDir: File) {
        ZipInputStream(zipFile.inputStream()).use { zip ->
            generateSequence { zip.nextEntry }.forEach { entry ->
                val out = File(outputDir, entry.name)
                val canonicalOut = out.canonicalPath
                val canonicalRoot = outputDir.canonicalPath + File.separator
                if (!canonicalOut.startsWith(canonicalRoot)) {
                    throw IllegalStateException("Blocked zip-slip path: ${entry.name}")
                }

                if (entry.isDirectory) {
                    out.mkdirs()
                } else {
                    out.parentFile?.mkdirs()
                    FileOutputStream(out).use { sink ->
                        zip.copyTo(sink)
                    }
                }
                zip.closeEntry()
            }
        }
    }
}

