package com.hustnav.kiosk.localization

import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

class LocalizationCompletenessTest {
    @Test
    fun `vi and default string tables have matching keys`() {
        val base = extractStringKeys(File("src/main/res/values/strings.xml"))
        val vi = extractStringKeys(File("src/main/res/values-vi/strings.xml"))
        assertEquals(base, vi)
    }

    private fun extractStringKeys(file: File): Set<String> {
        check(file.isFile) { "Missing file: ${file.path}" }
        val regex = Regex("""<string\s+name="([^"]+)"""")
        return regex.findAll(file.readText())
            .map { it.groupValues[1] }
            .toSet()
    }
}

