package com.contractmind.parsing.messaging;

import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("parseConsumer")
public class ParseConsumerHealthIndicator implements HealthIndicator {
    private final RabbitListenerEndpointRegistry registry;
    public ParseConsumerHealthIndicator(RabbitListenerEndpointRegistry registry) { this.registry = registry; }

    @Override
    public Health health() {
        boolean running = registry.getListenerContainers().stream().anyMatch(container -> container.isRunning());
        return running ? Health.up().withDetail("listener", "running").build()
                : Health.down().withDetail("listener", "stopped").build();
    }
}
