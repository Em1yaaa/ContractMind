package com.contractmind.parsing.messaging;

import com.contractmind.parsing.exception.RabbitPublishException;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class ParseTaskPublisher {
    private static final Logger log = LoggerFactory.getLogger(ParseTaskPublisher.class);
    private final RabbitTemplate rabbitTemplate;
    private final AsyncParsingProperties properties;

    public ParseTaskPublisher(RabbitTemplate rabbitTemplate, AsyncParsingProperties properties) {
        this.rabbitTemplate = rabbitTemplate;
        this.properties = properties;
        this.rabbitTemplate.setMandatory(true);
    }

    public void publishMain(ParseTaskMessage message) {
        publish(ParseMessagingNames.MAIN_EXCHANGE, ParseMessagingNames.MAIN_ROUTING_KEY, message);
    }

    public void publishRetry(ParseTaskMessage message) {
        publish(ParseMessagingNames.RETRY_EXCHANGE, ParseMessagingNames.RETRY_ROUTING_KEY, message);
    }

    public void publishDead(ParseTaskMessage message) {
        publish(ParseMessagingNames.DEAD_EXCHANGE, ParseMessagingNames.DEAD_ROUTING_KEY, message);
    }

    private void publish(String exchange, String routingKey, ParseTaskMessage message) {
        var correlation = new CorrelationData(message.messageId().toString());
        try {
            rabbitTemplate.convertAndSend(exchange, routingKey, message, outbound -> {
                outbound.getMessageProperties().setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                outbound.getMessageProperties().setCorrelationId(message.messageId().toString());
                return outbound;
            }, correlation);
            CorrelationData.Confirm confirm = correlation.getFuture().get(
                    properties.publishConfirmTimeoutSeconds(), TimeUnit.SECONDS);
            if (!confirm.isAck() || correlation.getReturned() != null) {
                throw new RabbitPublishException("RabbitMQ did not confirm a routable parse message");
            }
            log.info("Parse message published messageId={} taskId={} contractId={} attempt={}",
                    message.messageId(), message.taskId(), message.contractId(), message.attempt());
        } catch (RabbitPublishException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new RabbitPublishException("RabbitMQ parse message publication failed", exception);
        }
    }
}
