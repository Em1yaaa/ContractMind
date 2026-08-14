package com.contractmind.audit.messaging;
import java.util.Map; import org.springframework.amqp.core.*; import org.springframework.boot.context.properties.EnableConfigurationProperties; import org.springframework.context.annotation.*;
@Configuration @EnableConfigurationProperties({AuditProperties.class,com.contractmind.parsing.messaging.AsyncParsingProperties.class,com.contractmind.classification.config.ClassificationProperties.class})
public class AuditRabbitConfiguration {
 @Bean @Primary org.springframework.amqp.support.converter.MessageConverter auditMessageConverter(com.fasterxml.jackson.databind.ObjectMapper objectMapper){return new org.springframework.amqp.support.converter.Jackson2JsonMessageConverter(objectMapper);}
 @Bean DirectExchange auditExchange(){return new DirectExchange(AuditMessagingNames.MAIN_EXCHANGE,true,false);}
 @Bean DirectExchange auditRetryExchange(){return new DirectExchange(AuditMessagingNames.RETRY_EXCHANGE,true,false);}
 @Bean DirectExchange auditDeadExchange(){return new DirectExchange(AuditMessagingNames.DEAD_EXCHANGE,true,false);}
 @Bean Queue auditQueue(){return QueueBuilder.durable(AuditMessagingNames.MAIN_QUEUE).deadLetterExchange(AuditMessagingNames.DEAD_EXCHANGE).deadLetterRoutingKey(AuditMessagingNames.DEAD_KEY).build();}
 @Bean Queue auditRetryQueue(AuditProperties p){return QueueBuilder.durable(AuditMessagingNames.RETRY_QUEUE).withArguments(Map.of("x-message-ttl",p.retryDelayMilliseconds(),"x-dead-letter-exchange",AuditMessagingNames.MAIN_EXCHANGE,"x-dead-letter-routing-key",AuditMessagingNames.MAIN_KEY)).build();}
 @Bean Queue auditDeadQueue(){return QueueBuilder.durable(AuditMessagingNames.DEAD_QUEUE).build();}
 @Bean Binding auditBinding(Queue auditQueue,DirectExchange auditExchange){return BindingBuilder.bind(auditQueue).to(auditExchange).with(AuditMessagingNames.MAIN_KEY);}
 @Bean Binding auditRetryBinding(Queue auditRetryQueue,DirectExchange auditRetryExchange){return BindingBuilder.bind(auditRetryQueue).to(auditRetryExchange).with(AuditMessagingNames.RETRY_KEY);}
 @Bean Binding auditDeadBinding(Queue auditDeadQueue,DirectExchange auditDeadExchange){return BindingBuilder.bind(auditDeadQueue).to(auditDeadExchange).with(AuditMessagingNames.DEAD_KEY);}
}
