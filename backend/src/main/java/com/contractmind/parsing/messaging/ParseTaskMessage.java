package com.contractmind.parsing.messaging;

import java.time.Instant;
import java.util.UUID;

public record ParseTaskMessage(
        int schemaVersion,
        UUID messageId,
        Long taskId,
        Long contractId,
        Long documentId,
        int attempt,
        Instant createdAt) {

    public static ParseTaskMessage initial(Long taskId, Long contractId, Long documentId, UUID messageId) {
        return new ParseTaskMessage(1, messageId, taskId, contractId, documentId, 0, Instant.now());
    }

    public ParseTaskMessage nextAttempt() {
        return new ParseTaskMessage(schemaVersion, messageId, taskId, contractId, documentId, attempt + 1, Instant.now());
    }
}
