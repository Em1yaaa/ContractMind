package com.contractmind.classification.messaging;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import com.contractmind.classification.config.ClassificationProperties;
import com.contractmind.classification.entity.ClassificationTaskEntity;
import com.contractmind.classification.exception.ClassificationException;
import com.contractmind.classification.mapper.ClassificationTaskMapper;
import com.contractmind.classification.model.ClassificationDecision;
import com.contractmind.classification.model.ContractType;
import com.contractmind.classification.service.ClassificationExecutionService;
import com.contractmind.classification.service.ClassificationStateService;
import com.rabbitmq.client.Channel;
import io.micrometer.core.instrument.Timer;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

class ClassificationMessageListenerTest {
    ClassificationTaskMapper tasks = mock(ClassificationTaskMapper.class);
    ClassificationExecutionService execution = mock(ClassificationExecutionService.class);
    ClassificationStateService states = mock(ClassificationStateService.class);
    ClassificationPublisher publisher = mock(ClassificationPublisher.class);
    ClassificationMetrics metrics = mock(ClassificationMetrics.class);
    Timer.Sample sample = mock(Timer.Sample.class);
    Channel channel = mock(Channel.class);
    UUID messageId = UUID.randomUUID();
    ClassificationTaskMessage message = new ClassificationTaskMessage(1, messageId, 7L, 1L, 9L, 0, Instant.now());
    ClassificationMessageListener listener;

    @BeforeEach void setUp() {
        when(metrics.start()).thenReturn(sample);
        listener = new ClassificationMessageListener(tasks, execution, states, publisher,
                new ClassificationProperties(3, 30000, 300, 60000, true, false,
                        new BigDecimal("0.55"), true, "http://localhost:8000"), metrics);
    }

    @Test void duplicateSuccessfulMessageIsAcknowledgedWithoutExecution() throws Exception {
        when(tasks.selectById(7L)).thenReturn(task("SUCCESS", 1));
        listener.consume(message, raw(), channel);
        verify(channel).basicAck(11L, false); verifyNoInteractions(execution);
    }

    @Test void conditionalClaimProvidesDatabaseIdempotency() throws Exception {
        when(tasks.selectById(7L)).thenReturn(task("PENDING", 0));
        when(tasks.claim(eq(7L), anyString())).thenReturn(0);
        listener.consume(message, raw(), channel);
        verify(channel).basicAck(11L, false); verifyNoInteractions(execution);
    }

    @Test void retryableFailureUsesRetryQueue() throws Exception {
        when(tasks.selectById(7L)).thenReturn(task("PENDING", 1));
        when(tasks.claim(eq(7L), anyString())).thenReturn(1);
        when(execution.execute(7L)).thenThrow(new ClassificationException("QWEN_TIMEOUT", "timeout", true));
        listener.consume(message, raw(), channel);
        verify(states).retry(eq(7L), any(), eq("QWEN_TIMEOUT"), anyString());
        verify(publisher).retry(any()); verify(channel).basicAck(11L, false);
    }

    @Test void maximumAttemptsGoesToDeadLetter() throws Exception {
        when(tasks.selectById(7L)).thenReturn(task("PENDING", 3));
        when(tasks.claim(eq(7L), anyString())).thenReturn(1);
        when(execution.execute(7L)).thenThrow(new ClassificationException("QWEN_TIMEOUT", "timeout", true));
        listener.consume(message, raw(), channel);
        verify(states).fail(7L, "QWEN_TIMEOUT", "timeout", true);
        verify(publisher).dead(message); verify(channel).basicAck(11L, false);
    }

    @Test void successRecordsDecisionAndAcknowledges() throws Exception {
        when(tasks.selectById(7L)).thenReturn(task("PENDING", 0));
        when(tasks.claim(eq(7L), anyString())).thenReturn(1);
        var decision = new ClassificationDecision(ContractType.SERVICE, new BigDecimal("0.90"),
                "RULE", "rule-v1", "matched", List.of());
        when(execution.execute(7L)).thenReturn(decision);
        listener.consume(message, raw(), channel);
        verify(metrics).success(sample, decision); verify(channel).basicAck(11L, false);
    }

    @Test void malformedMessageIsRejectedWithoutRequeue() throws Exception {
        listener.consume(new ClassificationTaskMessage(9, messageId, 7L, 1L, 9L, 0, Instant.now()), raw(), channel);
        verify(channel).basicReject(11L, false); verify(metrics).invalid();
    }

    private ClassificationTaskEntity task(String status, int attempts) {
        var task = new ClassificationTaskEntity(); task.setId(7L); task.setContractId(1L);
        task.setParsedContentId(9L); task.setMessageId(messageId.toString());
        task.setStatus(status); task.setAttemptCount(attempts); return task;
    }
    private Message raw() { var properties = new MessageProperties(); properties.setDeliveryTag(11L); return new Message(new byte[0], properties); }
}
