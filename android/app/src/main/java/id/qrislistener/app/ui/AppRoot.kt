package id.qrislistener.app.ui

import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import id.qrislistener.app.Prefs
import id.qrislistener.app.R
import id.qrislistener.app.api.Discovery
import id.qrislistener.app.listener.QrisListenerService
import id.qrislistener.app.ui.check.CheckScreen
import id.qrislistener.app.ui.components.AppHeader
import id.qrislistener.app.ui.pairing.PairingScreen
import id.qrislistener.app.ui.settings.DiscoveryScreen
import id.qrislistener.app.ui.settings.MerchantAppsScreen
import id.qrislistener.app.ui.settings.PermissionsScreen
import id.qrislistener.app.ui.settings.SettingsScreen
import id.qrislistener.app.ui.status.StatusScreen
import id.qrislistener.app.ui.theme.LocalQrisTokens
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable
fun AppRoot(
    scannedText: String?,
    deepLink: Uri?,
    pendingCheckAmount: Long?,
    onConsumeCheckAmount: () -> Unit,
    onScan: () -> Unit,
    onConsumeScan: () -> Unit,
) {
    val context = LocalContext.current
    val prefs = remember { Prefs(context) }
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }
    var paired by remember { mutableStateOf(prefs.isPaired) }
    var notice by remember { mutableStateOf<String?>(null) }
    var nav by rememberSaveable(stateSaver = NavStateSaver) { mutableStateOf(NavState()) }

    // Unpaired: PairingScreen does its own discovery refresh.
    LaunchedEffect(Unit) {
        if (paired) withContext(Dispatchers.IO) { runCatching { Discovery.refresh(prefs, force = true) } }
    }

    LaunchedEffect(pendingCheckAmount, paired) {
        if (paired && pendingCheckAmount != null) nav = nav.forIncomingCheck()
    }

    // QR or pairing link arriving while already paired is dropped.
    LaunchedEffect(scannedText, deepLink, paired) {
        if (paired && (scannedText != null || deepLink != null)) onConsumeScan()
    }

    if (!paired) {
        Column(Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState())) {
            PairingScreen(
                scannedText = scannedText,
                deepLink = deepLink,
                onConsumeScan = onConsumeScan,
                onScan = onScan,
                notice = notice,
                onPaired = { name ->
                    nav = NavState()
                    notice = null
                    paired = true
                    QrisListenerService.keepAlive(context)
                    scope.launch { snackbar.showSnackbar("Terhubung sebagai \"$name\".") }
                },
            )
        }
        return
    }

    val t = LocalQrisTokens.current
    val holder = rememberSaveableStateHolder()
    // Closing a sub-screen drops its saved state (draft text, scroll) so it reopens fresh.
    val goBack = {
        nav.sub?.let { holder.removeState("${nav.tab.name}/${it.name}") }
        nav = nav.back()!!
    }
    BackHandler(enabled = nav.back() != null) { goBack() }
    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = { AppHeader(prefs.deviceName) },
        snackbarHost = { SnackbarHost(snackbar) },
        bottomBar = {
            Column {
                HorizontalDivider(thickness = 1.dp, color = t.line)
                NavigationBar(containerColor = MaterialTheme.colorScheme.surface, tonalElevation = 0.dp) {
                    val items = listOf(
                        Triple(Tab.STATUS, "Status", R.drawable.ic_tab_status),
                        Triple(Tab.CHECK, "Cek nominal", R.drawable.ic_tab_check),
                        Triple(Tab.SETTINGS, "Pengaturan", R.drawable.ic_tab_settings),
                    )
                    items.forEach { (tab, label, icon) ->
                        NavigationBarItem(
                            selected = nav.tab == tab,
                            onClick = { nav = nav.openTab(tab) },
                            icon = { Icon(painterResource(icon), contentDescription = null) },
                            label = { Text(label) },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = MaterialTheme.colorScheme.onSurface,
                                selectedTextColor = MaterialTheme.colorScheme.onSurface,
                                unselectedIconColor = t.ink2,
                                unselectedTextColor = t.ink2,
                                indicatorColor = t.surface2,
                            ),
                        )
                    }
                }
            }
        },
    ) { innerPadding ->
        Column(
            Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding)
                .imePadding(),
        ) {
            val sub = nav.sub
            holder.SaveableStateProvider(if (sub == null) nav.tab.name else "${nav.tab.name}/${sub.name}") {
                // Scroll state lives inside the provider so each tab and sub-screen keeps its own.
                Column(
                    Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    val back = goBack
                    when {
                        sub == SubScreen.MERCHANT_APPS -> MerchantAppsScreen(prefs, back)
                        sub == SubScreen.PERMISSIONS -> PermissionsScreen(prefs, back)
                        sub == SubScreen.DISCOVERY -> DiscoveryScreen(prefs, back)
                        nav.tab == Tab.STATUS -> StatusScreen(prefs, onOpen = { nav = nav.open(it) })
                        nav.tab == Tab.CHECK -> CheckScreen(prefs, pendingCheckAmount, onConsumeCheckAmount)
                        else -> SettingsScreen(prefs, onOpen = { nav = nav.open(it) }, onUnpaired = {
                            notice = "Perangkat diputuskan dari server."
                            paired = false
                        })
                    }
                }
            }
        }
    }
}
