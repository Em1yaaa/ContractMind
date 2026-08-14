package com.contractmind.classification.messaging;

import com.contractmind.classification.config.ClassificationProperties;
import com.contractmind.classification.entity.ClassificationTaskEntity;
import com.contractmind.classification.mapper.ClassificationTaskMapper;
import com.contractmind.classification.service.ClassificationStateService;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@org.springframework.context.annotation.Profile("legacy-stage-api")
public class ClassificationRecoveryScheduler {
    private static final Logger log = LoggerFactory.getLogger(ClassificationRecoveryScheduler.class);
    private final ClassificationTaskMapper tasks;
    private final ClassificationPublisher publisher;
    private final ClassificationStateService states;
    private final ClassificationProperties properties;

    public ClassificationRecoveryScheduler(ClassificationTaskMapper tasks,
            ClassificationPublisher publisher, ClassificationStateService states,
            ClassificationProperties properties) {
        this.tasks = tasks;
        this.publisher = publisher;
        this.states = states;
        this.properties = properties;
    }

    @Scheduled(fixedDelayString = "${contractmind.classification.recovery-scan-milliseconds:60000}")
    public void recover() {
        if (!properties.recoveryEnabled()) return;
        recoverStuck();
        republishPending();
    }

    private void recoverStuck() {
        LocalDateTime cutoff = LocalDateTime.now().minusSeconds(properties.stuckTimeoutSeconds());
        for (ClassificationTaskEntity task : tasks.stuck(cutoff)) {
            int attempts = task.getAttemptCount() == null ? 0 : task.getAttemptCount();
            if (attempts >= properties.maxAttempts()) {
                states.fail(task.getId(), "CLASSIFICATION_STUCK_TIMEOUT",
                        "Classification heartbeat timed out", true);
            } else if (tasks.recoverStuck(task.getId(), cutoff) == 1) {
                publish(task, attempts);
                log.warn("Recovered stuck classification task taskId={} contractId={} attempt={}",
                        task.getId(), task.getContractId(), attempts);
            }
        }
    }

    private void republishPending() {
        LocalDateTime cutoff = LocalDateTime.now().minusSeconds(10);
        for (ClassificationTaskEntity task : tasks.pending(cutoff)) {
            if (tasks.reservePending(task.getId(), cutoff) == 1) {
                publish(task, task.getAttemptCount() == null ? 0 : task.getAttemptCount());
            }
        }
    }

    private void publish(ClassificationTaskEntity task, int attempt) {
        try {
            publisher.main(new ClassificationTaskMessage(1, UUID.fromString(task.getMessageId()),
                    task.getId(), task.getContractId(), task.getParsedContentId(), attempt,
                    LocalDateTime.now().toInstant(ZoneOffset.UTC)));
        } catch (RuntimeException exception) {
            log.warn("Pending classification publication failed taskId={} contractId={} attempt={}",
                    task.getId(), task.getContractId(), attempt, exception);
        }
    }
}
