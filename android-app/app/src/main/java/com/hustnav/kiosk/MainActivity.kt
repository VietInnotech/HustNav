package com.hustnav.kiosk

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.lifecycle.viewmodel.compose.viewModel
import com.hustnav.kiosk.ui.KioskScreen
import com.hustnav.kiosk.ui.KioskViewModel
import com.hustnav.kiosk.ui.KioskViewModelFactory

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        setContent {
            val vm: KioskViewModel = viewModel(factory = KioskViewModelFactory(applicationContext))
            KioskScreen(viewModel = vm)
        }
    }
}

