package com.contractmind.classification.messaging;

import com.contractmind.messaging.ReliableJsonPublisher;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class ClassificationPublisher {
    private final ReliableJsonPublisher publisher;
    private final long confirmTimeoutSeconds;

    public ClassificationPublisher(ReliableJsonPublisher publisher,
            @Value("${contractmind.parsing.async.publish-confirm-timeout-seconds:5}")
            long confirmTimeoutSeconds) {
        this.publisher = publisher;
        this.confirmTimeoutSeconds = confirmTimeoutSeconds;
    }

    public void main(ClassificationTaskMessage message) {
        send(ClassificationMessagingNames.MAIN_EXCHANGE, ClassificationMessagingNames.MAIN_KEY, message);
    }
    public void retry(ClassificationTaskMessage message) {
        send(ClassificationMessagingNames.RETRY_EXCHANGE, ClassificationMessagingNames.RETRY_KEY, message);
    }
    public void dead(ClassificationTaskMessage message) {
        send(ClassificationMessagingNames.DLX, ClassificationMessagingNames.DEAD_KEY, message);
    }
    private void send(String exchange, String routingKey, ClassificationTaskMessage message) {
        publisher.publish(exchange, routingKey, message, message.messageId().toString(), confirmTimeoutSeconds);
    }
}
