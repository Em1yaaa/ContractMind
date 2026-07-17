package com.contractmind.parsing.messaging;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import com.contractmind.parsing.service.ParseTaskStateService;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class ParseTaskRecoverySchedulerTest {
    @Test void staleParsingTaskIsConditionallyRecoveredAndRepublished() {
        ContractParseTaskMapper tasks = mock(ContractParseTaskMapper.class);
        ParseTaskPublisher publisher = mock(ParseTaskPublisher.class);
        ParseTaskStateService states = mock(ParseTaskStateService.class);
        ContractParseTaskEntity task = task("PARSING", 1);
        when(tasks.findStuckForRecovery(any(), eq(100))).thenReturn(List.of(task));
        when(tasks.recoverStuck(eq(7L), any())).thenReturn(1);
        when(tasks.findPendingForRecovery(any(), eq(100))).thenReturn(List.of());
        new ParseTaskRecoveryScheduler(tasks, publisher, states, properties()).recover();
        verify(publisher).publishMain(argThat(message -> message.taskId().equals(7L) && message.attempt() == 1));
    }

    @Test void exhaustedStaleTaskFailsWithoutRepublish() {
        ContractParseTaskMapper tasks = mock(ContractParseTaskMapper.class);
        ParseTaskPublisher publisher = mock(ParseTaskPublisher.class);
        ParseTaskStateService states = mock(ParseTaskStateService.class);
        when(tasks.findStuckForRecovery(any(), eq(100))).thenReturn(List.of(task("PARSING", 3)));
        when(tasks.findPendingForRecovery(any(), eq(100))).thenReturn(List.of());
        new ParseTaskRecoveryScheduler(tasks, publisher, states, properties()).recover();
        verify(states).failFinally(eq(7L), any()); verifyNoInteractions(publisher);
    }

    private ContractParseTaskEntity task(String status, int attempts) {
        var task = new ContractParseTaskEntity(); task.setId(7L); task.setContractId(1L); task.setDocumentId(2L);
        task.setStatus(status); task.setAttemptCount(attempts); task.setMessageId(UUID.randomUUID().toString()); return task;
    }
    private AsyncParsingProperties properties() { return new AsyncParsingProperties(3, 30000, 300, 60000, true, 5); }
}
