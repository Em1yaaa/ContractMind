package com.contractmind.audit.messaging;
import org.springframework.boot.context.properties.ConfigurationProperties;
@ConfigurationProperties("contractmind.audit")
public record AuditProperties(int maxAttempts,long retryDelayMilliseconds,long stuckTimeoutSeconds,long recoveryScanMilliseconds,boolean recoveryEnabled,long publishConfirmTimeoutSeconds) {
 public AuditProperties{if(maxAttempts<1)maxAttempts=3;if(retryDelayMilliseconds<1)retryDelayMilliseconds=30000;if(stuckTimeoutSeconds<1)stuckTimeoutSeconds=300;if(recoveryScanMilliseconds<1)recoveryScanMilliseconds=60000;if(publishConfirmTimeoutSeconds<1)publishConfirmTimeoutSeconds=5;}
}
