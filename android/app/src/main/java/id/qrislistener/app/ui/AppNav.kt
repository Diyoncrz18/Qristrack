package id.qrislistener.app.ui

import androidx.compose.runtime.saveable.listSaver

enum class Tab { STATUS, CHECK, SETTINGS }

enum class SubScreen { MERCHANT_APPS, PERMISSIONS, DISCOVERY }

data class NavState(val tab: Tab = Tab.STATUS, val sub: SubScreen? = null)

/** Null means leave the app. */
fun NavState.back(): NavState? = when {
    sub != null -> copy(sub = null)
    tab != Tab.STATUS -> NavState(Tab.STATUS)
    else -> null
}

fun NavState.openTab(t: Tab) = NavState(t)

fun NavState.open(s: SubScreen) = copy(sub = s)

fun NavState.forIncomingCheck() = NavState(Tab.CHECK)

val NavStateSaver = listSaver<NavState, String>(
    save = { listOf(it.tab.name, it.sub?.name ?: "") },
    restore = { NavState(Tab.valueOf(it[0]), it[1].takeIf { n -> n.isNotEmpty() }?.let(SubScreen::valueOf)) },
)
