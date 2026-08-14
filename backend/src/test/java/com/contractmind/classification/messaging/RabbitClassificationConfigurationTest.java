package com.contractmind.classification.messaging;

import static org.assertj.core.api.Assertions.assertThat;

import com.contractmind.classification.config.ClassificationProperties;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class RabbitClassificationConfigurationTest {
    RabbitClassificationConfiguration configuration = new RabbitClassificationConfiguration();

    @Test void allClassificationQueuesAreDurable() {
        assertThat(configuration.classificationQueue().isDurable()).isTrue();
        assertThat(configuration.classificationDeadQueue().isDurable()).isTrue();
        assertThat(configuration.classificationRetryQueue(properties()).isDurable()).isTrue();
    }

    @Test void retryQueueUsesTtlAndRoutesBackToMainExchange() {
        var arguments = configuration.classificationRetryQueue(properties()).getArguments();
        assertThat(arguments.get("x-message-ttl")).isEqualTo(30000L);
        assertThat(arguments.get("x-dead-letter-exchange")).isEqualTo(ClassificationMessagingNames.MAIN_EXCHANGE);
    }

    private ClassificationProperties properties() {
        return new ClassificationProperties(3, 30000, 300, 60000, true, false,
                new BigDecimal("0.55"), true, "http://localhost:8000");
    }
}
