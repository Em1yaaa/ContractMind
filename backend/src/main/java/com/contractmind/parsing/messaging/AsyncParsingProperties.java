package com.contractmind.parsing.messaging;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("contractmind.parsing.async")
public record AsyncParsingProperties(
        int maxAttempts,
        long retryDelayMilliseconds,
        long stuckTimeoutSeconds,
        long recoveryScanMilliseconds,
        boolean recoveryEnabled,
        long publishConfirmTimeoutSeconds) {}
