package com.contractmind.parsing.messaging;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.exception.DocumentParseException;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import com.contractmind.parsing.model.ParseErrorCode;
import com.contractmind.parsing.service.ContractParsingService;
import com.contractmind.parsing.service.ParseFailureClassifier;
import com.contractmind.parsing.service.ParseTaskStateService;
import com.rabbitmq.client.Channel;
import io.micrometer.core.instrument.Timer;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

class ContractParseMessageListenerTest {
    ContractParseTaskMapper tasks = mock(ContractParseTaskMapper.class);
    ContractParsingService parsing = mock(ContractParsingService.class);
    ParseTaskStateService states = mock(ParseTaskStateService.class);
    ParseTaskPublisher publisher = mock(ParseTaskPublisher.class);
    ParseMetrics metrics = mock(ParseMetrics.class);
    Timer.Sample sample = mock(Timer.Sample.class);
    Channel channel = mock(Channel.class);
    ContractParseMessageListener listener;
    UUID messageId = UUID.randomUUID();
    ParseTaskMessage message = new ParseTaskMessage(1, messageId, 7L, 1L, 2L, 0, Instant.now());

    @BeforeEach void setUp() {
        when(metrics.start()).thenReturn(sample);
        listener = new ContractParseMessageListener(tasks, parsing, new ParseFailureClassifier(), states,
                publisher, new AsyncParsingProperties(3, 30000, 300, 60000, true, 5), metrics);
    }

    @Test void duplicateSuccessIsAcknowledgedWithoutParsing() throws Exception {
        ContractParseTaskEntity task = task("SUCCESS", 1); when(tasks.selectById(7L)).thenReturn(task);
        listener.consume(message, raw(), channel);
        verify(channel).basicAck(11L, false); verifyNoInteractions(parsing);
    }

    @Test void onlyClaimWinnerMayParse() throws Exception {
        when(tasks.selectById(7L)).thenReturn(task("PENDING", 0)); when(tasks.claim(eq(7L), anyString())).thenReturn(0);
        listener.consume(message, raw(), channel);
        verify(channel).basicAck(11L, false); verifyNoInteractions(parsing);
    }

    @Test void retryableFailureIsPublishedToRetryQueue() throws Exception {
        ContractParseTaskEntity task = task("PENDING", 1); when(tasks.selectById(7L)).thenReturn(task);
        when(tasks.claim(eq(7L), anyString())).thenReturn(1);
        doThrow(new DocumentParseException(ParseErrorCode.OCR_SERVICE_UNAVAILABLE, "OCR unavailable"))
                .when(parsing).executeTask(7L);
        listener.consume(message, raw(), channel);
        verify(states).scheduleRetry(eq(7L), any(), any()); verify(publisher).publishRetry(any());
        verify(channel).basicAck(11L, false); verify(metrics).retry(sample);
    }

    @Test void nonRetryableFailureGoesDirectlyToFinalFailure() throws Exception {
        ContractParseTaskEntity task = task("PENDING", 1); when(tasks.selectById(7L)).thenReturn(task);
        when(tasks.claim(eq(7L), anyString())).thenReturn(1);
        doThrow(new DocumentParseException(ParseErrorCode.CORRUPTED_DOCUMENT, "damaged"))
                .when(parsing).executeTask(7L);
        listener.consume(message, raw(), channel);
        verify(states).failFinally(eq(7L), any()); verify(publisher).publishDead(message);
        verify(channel).basicAck(11L, false); verify(metrics).dead(sample);
    }

    @Test void invalidMessageIsRejectedWithoutRequeue() throws Exception {
        ParseTaskMessage invalid = new ParseTaskMessage(99, messageId, 7L, 1L, 2L, 0, Instant.now());
        listener.consume(invalid, raw(), channel);
        verify(channel).basicReject(11L, false); verifyNoInteractions(parsing);
    }

    private ContractParseTaskEntity task(String status, int attempts) {
        var task = new ContractParseTaskEntity(); task.setId(7L); task.setContractId(1L); task.setDocumentId(2L);
        task.setMessageId(messageId.toString()); task.setStatus(status); task.setAttemptCount(attempts); return task;
    }

    private Message raw() { MessageProperties properties = new MessageProperties(); properties.setDeliveryTag(11L); return new Message(new byte[0], properties); }
}
