package com.contractmind.audit.messaging;
import static org.assertj.core.api.Assertions.*;import org.junit.jupiter.api.Test;
class AuditRabbitConfigurationTest{private final AuditRabbitConfiguration config=new AuditRabbitConfiguration();private final AuditProperties properties=new AuditProperties(3,30000,300,60000,true,5);
 @Test void declaresOnlyDurableCompetitionAuditTopology(){assertThat(config.auditExchange().isDurable()).isTrue();assertThat(config.auditQueue().isDurable()).isTrue();assertThat(config.auditQueue().getName()).isEqualTo("contract.audit.queue");assertThat(config.auditDeadQueue().getName()).isEqualTo("contract.audit.dead.queue");}
 @Test void retryQueueHasFiniteTtlAndReturnsToMainExchange(){var queue=config.auditRetryQueue(properties);assertThat(queue.getArguments()).containsEntry("x-message-ttl",30000L).containsEntry("x-dead-letter-exchange","contract.audit.exchange").containsEntry("x-dead-letter-routing-key","contract.audit.run");}}
