package com.contractmind.parsing.messaging;

import com.contractmind.parsing.exception.RabbitPublishException;
import com.contractmind.messaging.ReliableJsonPublisher;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class ParseTaskPublisher {
    private static final Logger log = LoggerFactory.getLogger(ParseTaskPublisher.class);
    private final AsyncParsingProperties properties;
    private final ReliableJsonPublisher reliable;

    public ParseTaskPublisher(ReliableJsonPublisher reliable, AsyncParsingProperties properties) {
        this.reliable = reliable;
        this.properties = properties;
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
        try {
            reliable.publish(exchange,routingKey,message,message.messageId().toString(),properties.publishConfirmTimeoutSeconds());
            log.info("Parse message published messageId={} taskId={} contractId={} attempt={}",
                    message.messageId(), message.taskId(), message.contractId(), message.attempt());
        } catch (RabbitPublishException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new RabbitPublishException("RabbitMQ parse message publication failed", exception);
        }
    }
}
