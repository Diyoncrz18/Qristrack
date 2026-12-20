package id.qrislistener.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AppNavTest {
    @Test fun back_closesSubScreenFirst() =
        assertEquals(NavState(Tab.STATUS), NavState(Tab.STATUS, SubScreen.PERMISSIONS).back())
    @Test fun back_fromOtherTab_goesToStatus() = assertEquals(NavState(Tab.STATUS), NavState(Tab.SETTINGS).back())
    @Test fun back_fromStatus_exits() = assertNull(NavState(Tab.STATUS).back())
    @Test fun openTab_clearsSubScreen() =
        assertEquals(NavState(Tab.CHECK), NavState(Tab.SETTINGS, SubScreen.DISCOVERY).openTab(Tab.CHECK))
    @Test fun open_keepsTab() =
        assertEquals(NavState(Tab.STATUS, SubScreen.PERMISSIONS), NavState(Tab.STATUS).open(SubScreen.PERMISSIONS))
    @Test fun incomingCheck_opensCheckTab_fromSubScreen() =
        assertEquals(NavState(Tab.CHECK), NavState(Tab.SETTINGS, SubScreen.MERCHANT_APPS).forIncomingCheck())
}
