package com.contractmind.parsing.messaging;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class RabbitParseConfigurationTest {
    @Test void queuesAreDurableAndRetryReturnsToMainExchange() {
        var configuration = new RabbitParseConfiguration();
        var properties = new AsyncParsingProperties(3, 30000, 300, 60000, true, 5);
        var main = configuration.parseQueue(); var retry = configuration.parseRetryQueue(properties); var dead = configuration.parseDeadQueue();
        assertThat(main.isDurable()).isTrue(); assertThat(retry.isDurable()).isTrue(); assertThat(dead.isDurable()).isTrue();
        assertThat(retry.getArguments()).containsEntry("x-message-ttl", 30000L)
                .containsEntry("x-dead-letter-exchange", ParseMessagingNames.MAIN_EXCHANGE)
                .containsEntry("x-dead-letter-routing-key", ParseMessagingNames.MAIN_ROUTING_KEY);
    }

    @Test void messageContainsNoContractText() {
        assertThat(java.util.Arrays.stream(ParseTaskMessage.class.getRecordComponents()).map(component -> component.getName()))
                .doesNotContain("rawText", "cleanText", "chunkText");
    }
}
