package com.contractmind.classification.messaging;

import com.contractmind.classification.config.ClassificationProperties;
import com.contractmind.classification.entity.ClassificationTaskEntity;
import com.contractmind.classification.exception.ClassificationException;
import com.contractmind.classification.mapper.ClassificationTaskMapper;
import com.contractmind.classification.model.ClassificationDecision;
import com.contractmind.classification.service.ClassificationExecutionService;
import com.contractmind.classification.service.ClassificationStateService;
import com.rabbitmq.client.Channel;
import io.micrometer.core.instrument.Timer;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.time.Duration;
import java.time.LocalDateTime;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
@org.springframework.context.annotation.Profile("legacy-stage-api")
public class ClassificationMessageListener {
    private static final Logger log = LoggerFactory.getLogger(ClassificationMessageListener.class);
    private final ClassificationTaskMapper tasks;
    private final ClassificationExecutionService execution;
    private final ClassificationStateService states;
    private final ClassificationPublisher publisher;
    private final ClassificationProperties properties;
    private final ClassificationMetrics metrics;
    private final String workerId = ManagementFactory.getRuntimeMXBean().getName();

    public ClassificationMessageListener(ClassificationTaskMapper tasks,
            ClassificationExecutionService execution, ClassificationStateService states,
            ClassificationPublisher publisher, ClassificationProperties properties,
            ClassificationMetrics metrics) {
        this.tasks = tasks;
        this.execution = execution;
        this.states = states;
        this.publisher = publisher;
        this.properties = properties;
        this.metrics = metrics;
    }

    @RabbitListener(queues = ClassificationMessagingNames.MAIN_QUEUE)
    public void consume(ClassificationTaskMessage message, Message raw, Channel channel) throws IOException {
        long tag = raw.getMessageProperties().getDeliveryTag();
        if (!valid(message)) {
            log.warn("Rejected invalid classification message");
            metrics.invalid();
            channel.basicReject(tag, false);
            return;
        }
        ClassificationTaskEntity task = tasks.selectById(message.taskId());
        if (!matches(task, message)) {
            log.warn("Rejected inconsistent classification message messageId={} taskId={} contractId={}",
                    message.messageId(), message.taskId(), message.contractId());
            metrics.invalid();
            channel.basicReject(tag, false);
            return;
        }
        if ("SUCCESS".equals(task.getStatus()) || "FAILED".equals(task.getStatus())) {
            channel.basicAck(tag, false);
            return;
        }
        if (tasks.claim(task.getId(), workerId) != 1) {
            channel.basicAck(tag, false);
            return;
        }

        Timer.Sample sample = metrics.start();
        try {
            ClassificationDecision decision = execution.execute(task.getId());
            metrics.success(sample, decision);
            channel.basicAck(tag, false);
            log.info("Classification succeeded messageId={} taskId={} contractId={} typeCode={} classifier={}",
                    message.messageId(), task.getId(), task.getContractId(),
                    decision.type().name(), decision.classifierType());
        } catch (Exception exception) {
            handleFailure(message, tag, channel, exception, sample);
        }
    }

    private void handleFailure(ClassificationTaskMessage message, long tag, Channel channel,
            Exception failure, Timer.Sample sample) throws IOException {
        ClassificationException classified = classify(failure);
        ClassificationTaskEntity task = tasks.selectById(message.taskId());
        int attempts = task == null || task.getAttemptCount() == null
                ? message.attempt() + 1 : task.getAttemptCount();
        try {
            if (classified.retryable() && attempts < properties.maxAttempts()) {
                states.retry(message.taskId(), LocalDateTime.now().plus(
                        Duration.ofMillis(properties.retryDelayMilliseconds())),
                        classified.code(), classified.getMessage());
                publisher.retry(message.next());
                metrics.retry(sample);
                channel.basicAck(tag, false);
                log.warn("Classification scheduled for retry messageId={} taskId={} attempt={} errorCode={}",
                        message.messageId(), message.taskId(), attempts, classified.code());
            } else {
                states.fail(message.taskId(), classified.code(), classified.getMessage(), classified.retryable());
                publisher.dead(message);
                metrics.dead(sample);
                channel.basicAck(tag, false);
                log.warn("Classification failed finally messageId={} taskId={} attempt={} errorCode={}",
                        message.messageId(), message.taskId(), attempts, classified.code());
            }
        } catch (RuntimeException publicationFailure) {
            log.error("Classification failure transition publication failed messageId={} taskId={}",
                    message.messageId(), message.taskId(), publicationFailure);
            channel.basicReject(tag, false);
        }
    }

    private ClassificationException classify(Exception failure) {
        if (failure instanceof ClassificationException exception) return exception;
        return new ClassificationException("CLASSIFICATION_INTERNAL_ERROR",
                "Classification failed unexpectedly", true, failure);
    }

    private boolean valid(ClassificationTaskMessage message) {
        return message != null && message.schemaVersion() == 1 && message.messageId() != null
                && message.taskId() != null && message.contractId() != null
                && message.parsedContentId() != null && message.attempt() >= 0;
    }

    private boolean matches(ClassificationTaskEntity task, ClassificationTaskMessage message) {
        return task != null && message.contractId().equals(task.getContractId())
                && message.parsedContentId().equals(task.getParsedContentId())
                && message.messageId().toString().equals(task.getMessageId());
    }
}
