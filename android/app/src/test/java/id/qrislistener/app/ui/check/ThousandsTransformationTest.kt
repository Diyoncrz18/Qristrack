package id.qrislistener.app.ui.check

import androidx.compose.ui.text.AnnotatedString
import org.junit.Test
import org.junit.Assert.assertEquals

class ThousandsTransformationTest {
    @Test
    fun groupsAndMapsOffsets() {
        val t = ThousandsTransformation().filter(AnnotatedString("25000"))
        assertEquals("25.000", t.text.text)
        for (o in 0..5) assertEquals(originalToTransformed(5, o), t.offsetMapping.originalToTransformed(o))
        assertEquals(6, t.offsetMapping.originalToTransformed(5))
        assertEquals(5, t.offsetMapping.transformedToOriginal(6))
    }
}
