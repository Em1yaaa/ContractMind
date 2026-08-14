package com.contractmind.parsing.messaging;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import com.contractmind.parsing.exception.RabbitPublishException;
import com.contractmind.messaging.ReliableJsonPublisher;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

class ParseTaskPublisherTest {
    @Test void waitsForPositivePublisherConfirm() {
        RabbitTemplate template = mock(RabbitTemplate.class);
        doAnswer(invocation -> {
            CorrelationData data = invocation.getArgument(4);
            data.getFuture().complete(new CorrelationData.Confirm(true, null));
            return null;
        }).when(template).convertAndSend(anyString(), anyString(), any(), any(MessagePostProcessor.class), any(CorrelationData.class));
        var publisher = new ParseTaskPublisher(new ReliableJsonPublisher(template), properties());
        publisher.publishMain(ParseTaskMessage.initial(1L, 2L, 3L, UUID.randomUUID()));
        verify(template).setMandatory(true);
    }

    @Test void nackBecomesRecoverableBusinessFailure() {
        RabbitTemplate template = mock(RabbitTemplate.class);
        doAnswer(invocation -> {
            CorrelationData data = invocation.getArgument(4);
            data.getFuture().complete(new CorrelationData.Confirm(false, "nack"));
            return null;
        }).when(template).convertAndSend(anyString(), anyString(), any(), any(MessagePostProcessor.class), any(CorrelationData.class));
        var publisher = new ParseTaskPublisher(new ReliableJsonPublisher(template), properties());
        assertThatThrownBy(() -> publisher.publishMain(ParseTaskMessage.initial(1L, 2L, 3L, UUID.randomUUID())))
                .isInstanceOf(RabbitPublishException.class);
    }

    private AsyncParsingProperties properties() { return new AsyncParsingProperties(3, 30000, 300, 60000, true, 5); }
}
