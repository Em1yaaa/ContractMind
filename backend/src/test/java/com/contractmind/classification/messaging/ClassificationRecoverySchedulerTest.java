package com.contractmind.classification.messaging;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import com.contractmind.classification.config.ClassificationProperties;
import com.contractmind.classification.entity.ClassificationTaskEntity;
import com.contractmind.classification.mapper.ClassificationTaskMapper;
import com.contractmind.classification.service.ClassificationStateService;
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class ClassificationRecoverySchedulerTest {
    ClassificationTaskMapper tasks = mock(ClassificationTaskMapper.class);
    ClassificationPublisher publisher = mock(ClassificationPublisher.class);
    ClassificationStateService states = mock(ClassificationStateService.class);
    ClassificationProperties properties = new ClassificationProperties(3, 30000, 300, 60000,
            true, false, new BigDecimal("0.55"), true, "http://localhost:8000");

    @Test void republishesPendingTaskAfterReservation() {
        var task = task("PENDING", 0); when(tasks.stuck(any())).thenReturn(List.of());
        when(tasks.pending(any())).thenReturn(List.of(task)); when(tasks.reservePending(eq(7L), any())).thenReturn(1);
        new ClassificationRecoveryScheduler(tasks, publisher, states, properties).recover();
        verify(publisher).main(argThat(message -> message.taskId().equals(7L)));
    }

    @Test void recoversStuckTaskButFailsExhaustedTask() {
        var recoverable = task("CLASSIFYING", 1); var exhausted = task("CLASSIFYING", 3); exhausted.setId(8L);
        when(tasks.stuck(any())).thenReturn(List.of(recoverable, exhausted));
        when(tasks.recoverStuck(eq(7L), any())).thenReturn(1); when(tasks.pending(any())).thenReturn(List.of());
        new ClassificationRecoveryScheduler(tasks, publisher, states, properties).recover();
        verify(publisher).main(any());
        verify(states).fail(8L, "CLASSIFICATION_STUCK_TIMEOUT", "Classification heartbeat timed out", true);
    }

    private ClassificationTaskEntity task(String status, int attempts) {
        var task = new ClassificationTaskEntity(); task.setId(7L); task.setContractId(1L); task.setParsedContentId(9L);
        task.setMessageId(UUID.randomUUID().toString()); task.setStatus(status); task.setAttemptCount(attempts); return task;
    }
}
