package com.contractmind.messaging;

import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class ReliableJsonPublisher {
    private final RabbitTemplate template;

    public ReliableJsonPublisher(RabbitTemplate template) {
        this.template = template;
        this.template.setMandatory(true);
    }

    public void publish(String exchange, String routingKey, Object payload,
            String messageId, long timeoutSeconds) {
        CorrelationData correlation = new CorrelationData(messageId);
        try {
            template.convertAndSend(exchange, routingKey, payload, message -> {
                message.getMessageProperties().setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                message.getMessageProperties().setCorrelationId(messageId);
                return message;
            }, correlation);
            CorrelationData.Confirm confirm = correlation.getFuture().get(timeoutSeconds, TimeUnit.SECONDS);
            if (!confirm.isAck() || correlation.getReturned() != null) {
                throw new MessagingPublishException("RabbitMQ did not confirm a routable message");
            }
        } catch (MessagingPublishException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new MessagingPublishException("RabbitMQ message publication failed", exception);
        }
    }
}
