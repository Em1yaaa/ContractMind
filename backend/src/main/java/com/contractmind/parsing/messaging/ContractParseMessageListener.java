package com.contractmind.parsing.messaging;

import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import com.contractmind.parsing.service.ContractParsingService;
import com.contractmind.parsing.service.ParseFailureClassifier;
import com.contractmind.parsing.service.ParseTaskStateService;
import com.rabbitmq.client.Channel;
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
public class ContractParseMessageListener {
    private static final Logger log = LoggerFactory.getLogger(ContractParseMessageListener.class);
    private final ContractParseTaskMapper tasks;
    private final ContractParsingService parsing;
    private final ParseFailureClassifier classifier;
    private final ParseTaskStateService states;
    private final ParseTaskPublisher publisher;
    private final AsyncParsingProperties properties;
    private final ParseMetrics metrics;
    private final String workerId = ManagementFactory.getRuntimeMXBean().getName();

    public ContractParseMessageListener(ContractParseTaskMapper tasks, ContractParsingService parsing,
            ParseFailureClassifier classifier, ParseTaskStateService states,
            ParseTaskPublisher publisher, AsyncParsingProperties properties, ParseMetrics metrics) {
        this.tasks = tasks; this.parsing = parsing; this.classifier = classifier;
        this.states = states; this.publisher = publisher; this.properties = properties; this.metrics = metrics;
    }

    @RabbitListener(queues = ParseMessagingNames.MAIN_QUEUE)
    public void consume(ParseTaskMessage message, Message raw, Channel channel) throws IOException {
        long tag = raw.getMessageProperties().getDeliveryTag();
        if (!valid(message)) {
            log.warn("Rejected invalid parse message");
            channel.basicReject(tag, false);
            return;
        }
        ContractParseTaskEntity task = tasks.selectById(message.taskId());
        if (!matches(task, message)) {
            log.warn("Rejected inconsistent parse message messageId={} taskId={} contractId={} attempt={}",
                    message.messageId(), message.taskId(), message.contractId(), message.attempt());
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
        log.info("Parse message started messageId={} taskId={} contractId={} attempt={}",
                message.messageId(), message.taskId(), message.contractId(), message.attempt());
        var sample = metrics.start();
        try {
            parsing.executeTask(task.getId());
            metrics.success(sample);
            channel.basicAck(tag, false);
            log.info("Parse message succeeded messageId={} taskId={} contractId={} attempt={}",
                    message.messageId(), message.taskId(), message.contractId(), message.attempt());
        } catch (Exception failure) {
            handleFailure(message, tag, channel, failure, sample);
        }
    }

    private void handleFailure(ParseTaskMessage message, long tag, Channel channel, Exception failure, io.micrometer.core.instrument.Timer.Sample sample) throws IOException {
        ParseFailureClassifier.Failure classified = classifier.classify(failure);
        ContractParseTaskEntity task = tasks.selectById(message.taskId());
        int attempts = task == null || task.getAttemptCount() == null ? message.attempt() + 1 : task.getAttemptCount();
        try {
            if (classified.retryable() && attempts < properties.maxAttempts()) {
                states.scheduleRetry(message.taskId(), classified,
                        LocalDateTime.now().plus(Duration.ofMillis(properties.retryDelayMilliseconds())));
                publisher.publishRetry(message.nextAttempt());
                metrics.retry(sample);
                channel.basicAck(tag, false);
                log.warn("Parse message scheduled for retry messageId={} taskId={} contractId={} attempt={} errorCode={}",
                        message.messageId(), message.taskId(), message.contractId(), attempts, classified.code());
            } else {
                states.failFinally(message.taskId(), classified);
                publisher.publishDead(message);
                metrics.dead(sample);
                channel.basicAck(tag, false);
                log.warn("Parse message failed finally messageId={} taskId={} contractId={} attempt={} errorCode={}",
                        message.messageId(), message.taskId(), message.contractId(), attempts, classified.code());
            }
        } catch (RuntimeException publicationFailure) {
            log.error("Parse failure transition could not be published messageId={} taskId={} contractId={} attempt={}",
                    message.messageId(), message.taskId(), message.contractId(), attempts, publicationFailure);
            channel.basicReject(tag, false);
        }
    }

    private boolean valid(ParseTaskMessage message) {
        return message != null && message.schemaVersion() == 1 && message.messageId() != null
                && message.taskId() != null && message.contractId() != null && message.documentId() != null
                && message.attempt() >= 0;
    }

    private boolean matches(ContractParseTaskEntity task, ParseTaskMessage message) {
        return task != null && message.contractId().equals(task.getContractId())
                && message.documentId().equals(task.getDocumentId())
                && message.messageId().toString().equals(task.getMessageId());
    }
}
