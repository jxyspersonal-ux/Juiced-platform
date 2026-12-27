package com.juiced.payments

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.juiced.payments.hardware.StationCommandJournal
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class StationCommandJournalTest {
    private fun journal(): StationCommandJournal {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        context.getSharedPreferences("juiced_station_command_journal_v1", 0).edit().clear().commit()
        return StationCommandJournal(context)
    }

    private val hash = "0123456789abcdef".repeat(4)

    @Test fun commandIsDurablyClaimedOnlyOnce() {
        val journal = journal()
        val received = journal.recordReceived("cmd-1", hash)
        assertEquals(StationCommandJournal.State.RECEIVED, received.state)
        assertTrue(journal.claimForExecution("cmd-1"))
        assertFalse(journal.claimForExecution("cmd-1"))
        assertEquals(StationCommandJournal.State.EXECUTING, journal.get("cmd-1")?.state)
    }

    @Test fun interruptedExecutionRecoversAsUnknownAndCannotReplay() {
        val journal = journal()
        journal.recordReceived("cmd-2", hash)
        assertTrue(journal.claimForExecution("cmd-2"))

        // A new journal instance simulates process restart with the same durable preferences.
        val restarted = StationCommandJournal(
            InstrumentationRegistry.getInstrumentation().targetContext
        )
        val recovered = restarted.recoverInterruptedExecutions()
        assertEquals(1, recovered.size)
        assertEquals(StationCommandJournal.State.OUTCOME_UNKNOWN, restarted.get("cmd-2")?.state)
        assertFalse(restarted.claimForExecution("cmd-2"))
    }

    @Test fun commandIdCannotBeReusedForDifferentPayload() {
        val journal = journal()
        journal.recordReceived("cmd-3", hash)
        try {
            journal.recordReceived("cmd-3", "fedcba9876543210".repeat(4))
            fail("Expected payload mismatch to be rejected")
        } catch (_: IllegalArgumentException) {
            // Expected: stable command identity binds to one immutable payload.
        }
    }

    @Test fun terminalConfirmationIsIdempotentButCannotBeReopened() {
        val journal = journal()
        journal.recordReceived("cmd-4", hash)
        assertTrue(journal.claimForExecution("cmd-4"))
        journal.markConfirmed("cmd-4")
        journal.markConfirmed("cmd-4")
        assertEquals(StationCommandJournal.State.CONFIRMED, journal.get("cmd-4")?.state)
        assertFalse(journal.claimForExecution("cmd-4"))
    }
}
