package com.juiced.payments

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.juiced.payments.hardware.StationCommandJournal
import com.juiced.payments.hardware.StationCommandReceiver
import org.json.JSONObject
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

    @Test fun corruptedJournalStateFailsClosed() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        context.getSharedPreferences("juiced_station_command_journal_v1", 0).edit()
            .putString("command:cmd-corrupt", """{"commandId":"cmd-corrupt","payloadHash":"$hash","state":"UNKNOWN_STATE"}""")
            .commit()
        try {
            StationCommandJournal(context).recoverInterruptedExecutions()
            fail("Expected corrupt journal state to fail closed")
        } catch (_: IllegalStateException) {
            // Expected: do not accept commands when recovery cannot validate its journal.
        }
    }

    @Test fun mismatchedJournalIdentityFailsClosed() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        context.getSharedPreferences("juiced_station_command_journal_v1", 0).edit()
            .putString("command:cmd-key", """{"commandId":"cmd-other","payloadHash":"$hash","state":"RECEIVED"}""")
            .commit()
        try {
            StationCommandJournal(context).recoverInterruptedExecutions()
            fail("Expected journal key mismatch to fail closed")
        } catch (_: IllegalStateException) {
            // Expected: key and embedded command identity must agree.
        }
    }

    @Test fun lostAcknowledgmentResponseCanRetryWithoutLosingCommandIdentity() {
        val journal = journal()
        var acknowledgments = 0
        val receiver = StationCommandReceiver(journal) { commandId, stationDid, callback ->
            acknowledgments += 1
            assertEquals("cmd-retry", commandId)
            assertEquals("station-1", stationDid)
            assertEquals(StationCommandJournal.State.RECEIVED, journal.get(commandId)?.state)
            if (acknowledgments == 1) {
                callback(Result.failure(IllegalStateException("simulated lost HTTP response")))
            } else {
                callback(Result.success(JSONObject().put("acknowledged", true).put("duplicate", true)))
            }
        }
        val command = JSONObject()
            .put("command_id", "cmd-retry")
            .put("rental_id", "rental-12345678")
            .put("operation", "release_slot")
            .put("params", JSONObject().put("slot_number", 2).put("cable_type", 3).put("rental_id", "rental-12345678"))
        var firstFailed = false
        receiver.persistAndAcknowledge(command, "station-1") { firstFailed = it.isFailure }
        assertTrue(firstFailed)
        assertEquals(StationCommandJournal.State.RECEIVED, journal.get("cmd-retry")?.state)

        var secondSucceeded = false
        receiver.persistAndAcknowledge(command, "station-1") { secondSucceeded = it.isSuccess }
        assertTrue(secondSucceeded)
        assertEquals(2, acknowledgments)
        assertEquals(StationCommandJournal.State.RECEIVED, journal.get("cmd-retry")?.state)
    }

    @Test fun unsupportedOperationIsNotAcknowledgedOrPersisted() {
        val journal = journal()
        var acknowledgments = 0
        val receiver = StationCommandReceiver(journal) { _, _, _ -> acknowledgments += 1 }
        val command = JSONObject()
            .put("command_id", "cmd-unsafe")
            .put("rental_id", "rental-12345678")
            .put("operation", "unknown_motor_command")
            .put("params", JSONObject())
        try {
            receiver.persistAndAcknowledge(command, "station-1") { }
            fail("Expected unsupported operation to be rejected")
        } catch (_: IllegalArgumentException) {
            // Expected: unsupported commands must not be acknowledged.
        }
        assertEquals(0, acknowledgments)
        assertNull(journal.get("cmd-unsafe"))
    }
}
