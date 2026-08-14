package com.contractmind.parsing.messaging;

import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import com.contractmind.parsing.service.ParseFailureClassifier;
import com.contractmind.parsing.service.ParseTaskStateService;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@org.springframework.context.annotation.Profile("legacy-stage-api")
public class ParseTaskRecoveryScheduler {
    private static final Logger log = LoggerFactory.getLogger(ParseTaskRecoveryScheduler.class);
    private final ContractParseTaskMapper tasks;
    private final ParseTaskPublisher publisher;
    private final ParseTaskStateService states;
    private final AsyncParsingProperties properties;

    public ParseTaskRecoveryScheduler(ContractParseTaskMapper tasks, ParseTaskPublisher publisher,
            ParseTaskStateService states, AsyncParsingProperties properties) {
        this.tasks = tasks; this.publisher = publisher; this.states = states; this.properties = properties;
    }

    @Scheduled(fixedDelayString = "${contractmind.parsing.async.recovery-scan-milliseconds:60000}")
    public void recover() {
        if (!properties.recoveryEnabled()) return;
        recoverStuck();
        republishPending();
    }

    private void recoverStuck() {
        LocalDateTime cutoff = LocalDateTime.now().minusSeconds(properties.stuckTimeoutSeconds());
        for (ContractParseTaskEntity task : tasks.findStuckForRecovery(cutoff, 100)) {
            int attempts = task.getAttemptCount() == null ? 0 : task.getAttemptCount();
            if (attempts >= properties.maxAttempts()) {
                states.failFinally(task.getId(), new ParseFailureClassifier.Failure(
                        "PARSE_STUCK_TIMEOUT", "Parsing heartbeat timed out", true));
                continue;
            }
            if (tasks.recoverStuck(task.getId(), cutoff) == 1) {
                publish(task, attempts);
                log.warn("Recovered stuck parse task taskId={} contractId={} attempt={}",
                        task.getId(), task.getContractId(), attempts);
            }
        }
    }

    private void republishPending() {
        LocalDateTime cutoff = LocalDateTime.now().minusSeconds(10);
        for (ContractParseTaskEntity task : tasks.findPendingForRecovery(cutoff, 100)) {
            if (tasks.reservePendingRecovery(task.getId(), cutoff) == 1) publish(task, task.getAttemptCount());
        }
    }

    private void publish(ContractParseTaskEntity task, Integer attempt) {
        try {
            publisher.publishMain(new ParseTaskMessage(1, UUID.fromString(task.getMessageId()),
                    task.getId(), task.getContractId(), task.getDocumentId(), attempt == null ? 0 : attempt,
                    LocalDateTime.now().toInstant(ZoneOffset.UTC)));
        } catch (RuntimeException exception) {
            log.warn("Pending parse task publication failed taskId={} contractId={} attempt={}",
                    task.getId(), task.getContractId(), attempt, exception);
        }
    }
}
