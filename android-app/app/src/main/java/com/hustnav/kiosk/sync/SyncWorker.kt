package com.hustnav.kiosk.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.hustnav.kiosk.data.model.SyncStatus
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class SyncWorker(
    appContext: Context,
    params: WorkerParameters,
) : CoroutineWorker(appContext, params) {
    companion object {
        const val WORK_NAME = "hustnav-kiosk-sync"
    }

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val manager = SyncManager(applicationContext)
        val result = manager.runSync()
        when (result.status) {
            SyncStatus.UPDATED,
            SyncStatus.UNCHANGED,
            -> Result.success()

            SyncStatus.FAILED -> Result.retry()
        }
    }
}

