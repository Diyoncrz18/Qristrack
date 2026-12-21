package id.qrislistener.app

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.ContextCompat
import com.google.zxing.integration.android.IntentIntegrator
import id.qrislistener.app.listener.QrisListenerService
import id.qrislistener.app.ui.AppRoot
import id.qrislistener.app.ui.theme.QrisTheme

class MainActivity : ComponentActivity() {

    private var scannedText by mutableStateOf<String?>(null)
    private var deepLink by mutableStateOf<Uri?>(null)

    // Nominal dari notifikasi "Pembayaran belum cocok" (SendWorker
    // mengirim extra "checkAmount"); diisi ke field Cek Nominal.
    private var pendingCheckAmount by mutableStateOf<Long?>(null)

    private val notifPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Launch intent is read once: after rotation it would re-trigger the Cek tab.
        if (savedInstanceState == null) {
            deepLink = intent?.data
            pendingCheckAmount = intent?.getLongExtra("checkAmount", -1L)
                ?.takeIf { it > 0 }
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED
        ) {
            notifPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
        enableEdgeToEdge()
        setContent {
            QrisTheme {
                AppRoot(
                    scannedText = scannedText,
                    deepLink = deepLink,
                    pendingCheckAmount = pendingCheckAmount,
                    onConsumeCheckAmount = { pendingCheckAmount = null },
                    onScan = {
                        IntentIntegrator(this)
                            .setDesiredBarcodeFormats(IntentIntegrator.QR_CODE)
                            .setPrompt("Pindai QR kode pairing")
                            .setBeepEnabled(true)
                            .initiateScan()
                    },
                    onConsumeScan = { scannedText = null; deepLink = null },
                )
            }
        }
    }

    // Juga menangkap kembalinya kasir dari halaman izin notifikasi.
    override fun onResume() {
        super.onResume()
        QrisListenerService.keepAlive(this)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        deepLink = intent.data
        pendingCheckAmount = intent.getLongExtra("checkAmount", -1L)
            .takeIf { it > 0 }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        val result = IntentIntegrator.parseActivityResult(requestCode, resultCode, data)
        if (result != null && result.contents != null) {
            scannedText = result.contents
        } else {
            super.onActivityResult(requestCode, resultCode, data)
        }
    }
}

