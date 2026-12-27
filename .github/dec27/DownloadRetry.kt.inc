    // These run through NativeDownloads and the upstream test APK's provider.
    private val payload = "Qwen export".toByteArray()
    private fun start(f: Fixture, transfer: String, clip: Boolean = false) {
        f.send(begin(payload.size, transfer))
        assertEquals("ready", f.state())
        val frame = ByteBuffer.allocate(DownloadBuffer.HEADER_SIZE + payload.size)
            .put(transfer.toByteArray(Charsets.US_ASCII)).putInt(0).put(payload).array()
        f.downloads.receive(WebMessageCompat(frame), { true }) { error("Unexpected reply") }
        assertEquals("chunk", f.state())
        f.send(command("finish", transfer))
        assertEquals("choosing", f.state())
        val result = Intent().setData(DownloadsFixtureProvider.URI)
            .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
        if (clip) result.clipData = android.content.ClipData.newPlainText("test", "extra")
        f.downloads.result(Activity.RESULT_OK, result)
    }

    private fun until(label: String, ready: () -> Boolean) {
        val deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(15)
        do {
            if (ready()) return
            Thread.sleep(20)
        } while (System.nanoTime() < deadline)
        fail(label)
    }

    private fun checkRetry(clip: Boolean) {
        val nextId = "e".repeat(32)
        val f = Fixture(context)
        val message = if (clip) "The selected destination did not grant write access."
            else "Could not save the download. The destination may contain a partial file."
        provider("grant", if (clip) null else "fail-pipe")
        try {
            assertEquals(PackageManager.PERMISSION_GRANTED, context.checkUriPermission(
                DownloadsFixtureProvider.URI, Process.myPid(), Process.myUid(),
                Intent.FLAG_GRANT_WRITE_URI_PERMISSION))
            instrumentation.runOnMainSync { start(f, id, clip) }
            until("First request must report a failure") {
                var ready = false
                instrumentation.runOnMainSync { ready = f.replies.size >= 4 }
                ready
            }
            assertFalse(provider("status").getBoolean("opened"))
            if (!clip) assertTrue(provider("status").getBoolean("done"))
            instrumentation.runOnMainSync {
                assertEquals(listOf("ready", "chunk", "choosing", "error"),
                    f.replies.map { it.getString("state") })
                assertEquals(message, f.replies.last().getString("error"))
                assertFalse(f.downloads.awaitingResult)
                start(f, nextId)
                assertEquals(2, f.intents.size)
            }
            provider("resume")
            until("Retry must finish using the same controller and grant") {
                var saved = false
                instrumentation.runOnMainSync { saved = f.state() == "saved" }
                saved && provider("status").getBoolean("done")
            }
            val state = provider("status")
            assertNull(state.getString("error"))
            assertEquals(payload.size, state.getInt("count"))
            assertEquals(CRC32().apply { update(payload) }.value, state.getLong("crc"))
            instrumentation.runOnMainSync {
                assertEquals(listOf(id, nextId), f.replies.filter {
                    it.getString("state") in listOf("saved", "error", "cancelled")
                }.map { it.getString("id") })
                assertEquals(listOf("ready", "chunk", "choosing", "saved"),
                    f.replies.filter { it.getString("id") == nextId }.map { it.getString("state") })
            }
        } finally {
            provider("resume")
            instrumentation.runOnMainSync { f.downloads.cancel() }
        }
    }

    @Test fun failedPipeThenSuccessfulRetry() = checkRetry(clip = false)
    @Test fun extraClipDataRejectedWithValidWriteGrant() = checkRetry(clip = true)
}
