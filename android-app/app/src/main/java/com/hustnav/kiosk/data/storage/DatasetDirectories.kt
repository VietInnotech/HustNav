package com.hustnav.kiosk.data.storage

import android.content.Context
import android.util.AtomicFile
import java.io.File

class DatasetDirectories(context: Context) {
    private val root = File(context.filesDir, "datasets")
    private val versionsDir = File(root, "versions")
    private val stagingDir = File(root, "staging")
    private val pointersDir = File(root, "pointers")

    private val activePointer = AtomicFile(File(pointersDir, "active_version.txt"))
    private val lkgPointer = AtomicFile(File(pointersDir, "last_known_good_version.txt"))

    init {
        versionsDir.mkdirs()
        stagingDir.mkdirs()
        pointersDir.mkdirs()
    }

    fun stagingDirectory(version: String): File {
        val dir = File(stagingDir, version)
        if (dir.exists()) {
            dir.deleteRecursively()
        }
        dir.mkdirs()
        return dir
    }

    fun versionDirectory(version: String): File = File(versionsDir, version)

    fun activeVersion(): String? = readPointer(activePointer)

    fun activeDatasetDirectory(): File? = activeVersion()?.let(::versionDirectory)?.takeIf { it.isDirectory }

    fun setActiveVersion(version: String) {
        val previous = activeVersion()
        if (!previous.isNullOrBlank() && previous != version) {
            writePointer(lkgPointer, previous)
        }
        writePointer(activePointer, version)
    }

    fun lastKnownGoodVersion(): String? = readPointer(lkgPointer)

    fun promoteStagedToVersion(stagedDir: File, version: String) {
        val target = versionDirectory(version)
        if (target.exists()) {
            target.deleteRecursively()
        }
        if (!stagedDir.renameTo(target)) {
            throw IllegalStateException("Cannot promote staged dataset ${stagedDir.path} -> ${target.path}")
        }
        setActiveVersion(version)
    }

    private fun readPointer(pointer: AtomicFile): String? {
        val file = pointer.baseFile
        if (!file.isFile()) return null
        return try {
            String(pointer.readFully(), Charsets.UTF_8).trim().ifBlank { null }
        } catch (_: Exception) {
            null
        }
    }

    private fun writePointer(pointer: AtomicFile, value: String) {
        val out = pointer.startWrite()
        try {
            out.write(value.toByteArray(Charsets.UTF_8))
            pointer.finishWrite(out)
        } catch (t: Throwable) {
            pointer.failWrite(out)
            throw t
        }
    }
}

