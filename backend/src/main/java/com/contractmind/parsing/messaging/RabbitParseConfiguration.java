package com.contractmind.parsing.messaging;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Map;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.amqp.core.AcknowledgeMode;

@Configuration
@org.springframework.context.annotation.Profile("legacy-stage-api")
@EnableConfigurationProperties(AsyncParsingProperties.class)
public class RabbitParseConfiguration {
    @Bean MessageConverter parseMessageConverter(ObjectMapper objectMapper) {
        return new Jackson2JsonMessageConverter(objectMapper);
    }

    @Bean DirectExchange parseExchange() { return new DirectExchange(ParseMessagingNames.MAIN_EXCHANGE, true, false); }
    @Bean DirectExchange parseRetryExchange() { return new DirectExchange(ParseMessagingNames.RETRY_EXCHANGE, true, false); }
    @Bean DirectExchange parseDeadExchange() { return new DirectExchange(ParseMessagingNames.DEAD_EXCHANGE, true, false); }

    @Bean Queue parseQueue() {
        return QueueBuilder.durable(ParseMessagingNames.MAIN_QUEUE)
                .deadLetterExchange(ParseMessagingNames.DEAD_EXCHANGE)
                .deadLetterRoutingKey(ParseMessagingNames.DEAD_ROUTING_KEY)
                .build();
    }

    @Bean Queue parseRetryQueue(AsyncParsingProperties properties) {
        return QueueBuilder.durable(ParseMessagingNames.RETRY_QUEUE)
                .withArguments(Map.of(
                        "x-message-ttl", properties.retryDelayMilliseconds(),
                        "x-dead-letter-exchange", ParseMessagingNames.MAIN_EXCHANGE,
                        "x-dead-letter-routing-key", ParseMessagingNames.MAIN_ROUTING_KEY))
                .build();
    }

    @Bean Queue parseDeadQueue() { return QueueBuilder.durable(ParseMessagingNames.DEAD_QUEUE).build(); }
    @Bean Binding parseBinding(Queue parseQueue, DirectExchange parseExchange) { return BindingBuilder.bind(parseQueue).to(parseExchange).with(ParseMessagingNames.MAIN_ROUTING_KEY); }
    @Bean Binding retryBinding(Queue parseRetryQueue, DirectExchange parseRetryExchange) { return BindingBuilder.bind(parseRetryQueue).to(parseRetryExchange).with(ParseMessagingNames.RETRY_ROUTING_KEY); }
    @Bean Binding deadBinding(Queue parseDeadQueue, DirectExchange parseDeadExchange) { return BindingBuilder.bind(parseDeadQueue).to(parseDeadExchange).with(ParseMessagingNames.DEAD_ROUTING_KEY); }

    @Bean SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(ConnectionFactory connectionFactory, MessageConverter converter) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(converter);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
