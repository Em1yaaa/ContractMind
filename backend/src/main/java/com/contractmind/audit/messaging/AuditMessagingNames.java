package com.contractmind.audit.messaging;
public final class AuditMessagingNames { private AuditMessagingNames(){}
 public static final String MAIN_EXCHANGE="contract.audit.exchange",MAIN_QUEUE="contract.audit.queue",MAIN_KEY="contract.audit.run";
 public static final String RETRY_EXCHANGE="contract.audit.retry.exchange",RETRY_QUEUE="contract.audit.retry.queue",RETRY_KEY="contract.audit.retry";
 public static final String DEAD_EXCHANGE="contract.audit.dlx",DEAD_QUEUE="contract.audit.dead.queue",DEAD_KEY="contract.audit.dead";
}
