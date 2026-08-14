package com.contractmind.audit.messaging;

import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.contractmind.audit.ai.AiServiceException;
import com.contractmind.audit.entity.AuditTaskEntity;
import com.contractmind.audit.mapper.AuditTaskMapper;
import com.contractmind.audit.service.AuditExecutionService;
import com.rabbitmq.client.Channel;
import io.micrometer.core.instrument.Timer;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

class AuditMessageListenerTest {
    private final AuditTaskMapper tasks = mock(AuditTaskMapper.class);
    private final AuditExecutionService execution = mock(AuditExecutionService.class);
    private final AuditTaskPublisher publisher = mock(AuditTaskPublisher.class);
    private final AuditMetrics metrics = mock(AuditMetrics.class);
    private final Timer.Sample sample = mock(Timer.Sample.class);
    private final Channel channel = mock(Channel.class);
    private final UUID messageId = UUID.randomUUID();
    private final AuditTaskMessage message = new AuditTaskMessage(
            1, messageId, 7L, 4L, 2L, 0, Instant.now());
    private AuditMessageListener listener;

    @BeforeEach
    void setUp() {
        when(metrics.start()).thenReturn(sample);
        listener = new AuditMessageListener(tasks, execution, publisher,
                new AuditProperties(3, 30_000, 300, 60_000, true, 5), metrics);
    }

    @Test
    void llm503IsRetriedWithTheExplicitErrorCode() throws Exception {
        AuditTaskEntity task = task("PENDING", 1);
        when(tasks.selectById(7L)).thenReturn(task);
        when(tasks.claim(eq(7L), anyString())).thenReturn(1);
        doThrow(new AiServiceException("LLM_SERVICE_UNAVAILABLE", "unavailable", true, null))
                .when(execution).execute(7L);

        listener.consume(message, raw(), channel);

        verify(tasks).retry(eq(7L), eq("LLM_SERVICE_UNAVAILABLE"), eq("unavailable"), org.mockito.ArgumentMatchers.any());
        verify(publisher).retry(message.nextAttempt());
        verify(channel).basicAck(11L, false);
    }

    @Test
    void thirdFailureIsFinalAndKeepsTheSpecificErrorCode() throws Exception {
        AuditTaskEntity task = task("RETRY_WAIT", 3);
        when(tasks.selectById(7L)).thenReturn(task);
        when(tasks.claim(eq(7L), anyString())).thenReturn(1);
        doThrow(new AiServiceException("LLM_TIMEOUT", "timed out", true, null))
                .when(execution).execute(7L);

        listener.consume(message, raw(), channel);

        verify(tasks).fail(7L, "RETRY_EXHAUSTED", "LLM_TIMEOUT", "timed out");
        verify(publisher).dead(message);
        verify(channel).basicAck(11L, false);
    }

    @Test
    void duplicateDeliveryAfterSuccessDoesNotExecuteOrWriteResultsAgain() throws Exception {
        when(tasks.selectById(7L)).thenReturn(task("SUCCESS", 1));
        listener.consume(message, raw(), channel);
        listener.consume(message, raw(), channel);
        verify(channel, org.mockito.Mockito.times(2)).basicAck(11L, false);
        verifyNoInteractions(execution);
    }

    @Test
    void aSuccessfulRetryCompletesThroughTheSameTaskExecutionEntry() throws Exception {
        when(tasks.selectById(7L)).thenReturn(task("RETRY_WAIT", 2));
        when(tasks.claim(eq(7L), anyString())).thenReturn(1);
        listener.consume(message.nextAttempt(), raw(), channel);
        verify(execution).execute(7L);
        verify(metrics).success(sample);
        verify(channel).basicAck(11L, false);
    }

    private AuditTaskEntity task(String status, int attempts) {
        AuditTaskEntity task = new AuditTaskEntity();
        task.setId(7L); task.setContractId(4L); task.setDocumentId(2L);
        task.setMessageId(messageId.toString()); task.setStatus(status); task.setAttemptCount(attempts);
        return task;
    }

    private Message raw() {
        MessageProperties properties = new MessageProperties();
        properties.setDeliveryTag(11L);
        return new Message(new byte[0], properties);
    }
}
