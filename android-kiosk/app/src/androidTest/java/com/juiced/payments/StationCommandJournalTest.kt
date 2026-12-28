package com.juiced.payments

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.juiced.payments.hardware.StationCommandJournal
import com.juiced.payments.hardware.StationCommandReceiver
import com.juiced.payments.hardware.StationEventOutbox
import com.juiced.payments.hardware.StationTelemetryIngestor
import com.juiced.payments.hardware.Ts58TelemetryEventMapper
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

    private fun eventOutbox(): StationEventOutbox {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        context.getSharedPreferences("juiced_station_event_outbox_v1", 0).edit().clear().commit()
        return StationEventOutbox(context)
    }

    private fun sampleEvent(id: String = "event-12345678") = JSONObject()
        .put("station_did", "station-1")
        .put("event_id", id)
        .put("event_type", "dispense_confirmed")
        .put("rental_id", "rental-12345678")
        .put("slot_number", 2)
        .put("payload", JSONObject().put("sensor", "verified"))

    @Test fun eventOutboxPersistsStableIdentityAcrossRestart() {
        val outbox = eventOutbox()
        val event = sampleEvent()
        outbox.enqueue(event)
        val restarted = StationEventOutbox(
            InstrumentationRegistry.getInstrumentation().targetContext
        )
        val pending = restarted.pending()
        assertEquals(1, pending.size)
        assertEquals("event-12345678", pending.single().eventId)
        assertEquals(event.toString(), pending.single().payload.toString())
    }

    @Test fun eventIdCannotBeReusedForDifferentPayload() {
        val outbox = eventOutbox()
        outbox.enqueue(sampleEvent())
        try {
            outbox.enqueue(sampleEvent().put("slot_number", 3))
            fail("Expected event ID payload conflict")
        } catch (_: IllegalStateException) {
            // Expected: retries must preserve the original event body.
        }
    }

    @Test fun eventRemainsQueuedUntilServerAcknowledgment() {
        val outbox = eventOutbox()
        val event = sampleEvent()
        outbox.enqueue(event)
        // A simulated timeout does not call markDelivered, so retry is byte-for-byte stable.
        val retry = outbox.pending().single()
        assertEquals(event.toString(), retry.payload.toString())
        assertEquals("event-12345678", retry.eventId)
        outbox.markDelivered(retry.eventId)
        assertTrue(outbox.pending().isEmpty())
        outbox.markDelivered(retry.eventId) // idempotent acknowledgment handling
        assertTrue(outbox.pending().isEmpty())
    }

    @Test fun eventOutboxPreservesEnqueueOrderAcrossNonMonotonicIdsAndRestart() {
        val outbox = eventOutbox()
        val first = sampleEvent("zzzzzzzz-first")
        val second = sampleEvent("aaaaaaaa-second")
        val third = sampleEvent("mmmmmmmm-third")

        outbox.enqueue(first)
        outbox.enqueue(second)
        outbox.enqueue(third)

        val restarted = StationEventOutbox(
            InstrumentationRegistry.getInstrumentation().targetContext
        )
        assertEquals(
            listOf("zzzzzzzz-first", "aaaaaaaa-second", "mmmmmmmm-third"),
            restarted.pending().map { it.eventId }
        )

        // Acknowledging the head must expose the next event in original enqueue order.
        restarted.markDelivered("zzzzzzzz-first")
        assertEquals(
            listOf("aaaaaaaa-second", "mmmmmmmm-third"),
            restarted.pending().map { it.eventId }
        )
    }

    @Test fun legacyEventOutboxEntriesAreMigratedWithoutChangingPayloads() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val preferences = context.getSharedPreferences("juiced_station_event_outbox_v1", 0)
        preferences.edit().clear()
            .putString("event:legacy-event-b", sampleEvent("legacy-event-b").toString())
            .putString("event:legacy-event-a", sampleEvent("legacy-event-a").toString())
            .commit()

        val outbox = StationEventOutbox(context)
        val pending = outbox.pending()
        assertEquals(listOf("legacy-event-a", "legacy-event-b"), pending.map { it.eventId })
        assertEquals(sampleEvent("legacy-event-a").toString(), pending[0].payload.toString())
        assertEquals(sampleEvent("legacy-event-b").toString(), pending[1].payload.toString())

        // New entries must follow migrated entries regardless of their event ID sort order.
        outbox.enqueue(sampleEvent("00000000-new-event"))
        assertEquals(
            listOf("legacy-event-a", "legacy-event-b", "00000000-new-event"),
            outbox.pending().map { it.eventId }
        )
    }

    @Test fun corruptEventOutboxFailsClosed() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        context.getSharedPreferences("juiced_station_event_outbox_v1", 0).edit()
            .putString("event:event-corrupt1", "not-json")
            .commit()
        try {
            StationEventOutbox(context).pending()
            fail("Expected corrupted outbox to fail closed")
        } catch (_: IllegalStateException) {
            // Expected: don't discard events whose delivery state cannot be trusted.
        }
    }

    @Test fun verifiedTelemetryIsDurablyQueuedBeforeNetworkDelivery() {
        val outbox = eventOutbox()
        val ingestor = StationTelemetryIngestor(Ts58TelemetryEventMapper(), outbox)
        val mapping = ingestor.acceptVerifiedPayload(
            "station-1",
            "ACT:heartbeat;STATUS:0;CSQ:21;"
        ) { null }
        assertEquals("heartbeat", mapping.event?.getString("event_type"))
        val pending = outbox.pending()
        assertEquals(1, pending.size)
        assertEquals(mapping.event?.getString("event_id"), pending.single().eventId)
        assertEquals("station-1", pending.single().payload.getString("station_did"))
    }

    @Test fun successfulReturnTelemetryRequiresBatteryToRentalCorrelation() {
        val outbox = eventOutbox()
        val ingestor = StationTelemetryIngestor(Ts58TelemetryEventMapper(), outbox)
        try {
            ingestor.acceptVerifiedPayload(
                "station-1",
                "ACT:return_back;ID:BAT-123;SLOT:4;"
            ) { null }
            fail("Expected uncorrelated return to be rejected")
        } catch (_: IllegalStateException) {
            // Expected: never invent a rental ID for a returned battery.
        }
        assertTrue(outbox.pending().isEmpty())
        ingestor.acceptVerifiedPayload(
            "station-1",
            "ACT:return_back;ID:BAT-123;SLOT:4;"
        ) { "rental-12345678" }
        assertEquals("battery_returned", outbox.pending().single().payload.getString("event_type"))
    }

    @Test fun unsupportedAndOversizedEventsAreRejected() {
        val outbox = eventOutbox()
        try {
            outbox.enqueue(sampleEvent().put("event_type", "unknown_motor_state"))
            fail("Expected unsupported event type to be rejected")
        } catch (_: IllegalArgumentException) {
            // Expected: only server-supported event types enter the outbox.
        }
        try {
            outbox.enqueue(sampleEvent("event-large-123").put("payload", JSONObject().put("blob", "x".repeat(17_000))))
            fail("Expected oversized event to be rejected")
        } catch (_: IllegalArgumentException) {
            // Expected: enforce the server's 16 KB request limit locally.
        }
        assertTrue(outbox.pending().isEmpty())
    }
}
