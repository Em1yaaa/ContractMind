package com.contractmind.audit.messaging;
import com.contractmind.messaging.ReliableJsonPublisher; import org.springframework.stereotype.Component;
@Component public class AuditTaskPublisher {private final ReliableJsonPublisher publisher;private final AuditProperties properties;public AuditTaskPublisher(ReliableJsonPublisher p,AuditProperties a){publisher=p;properties=a;}
 public void main(AuditTaskMessage m){send(AuditMessagingNames.MAIN_EXCHANGE,AuditMessagingNames.MAIN_KEY,m);} public void retry(AuditTaskMessage m){send(AuditMessagingNames.RETRY_EXCHANGE,AuditMessagingNames.RETRY_KEY,m);} public void dead(AuditTaskMessage m){send(AuditMessagingNames.DEAD_EXCHANGE,AuditMessagingNames.DEAD_KEY,m);}
 private void send(String e,String k,AuditTaskMessage m){publisher.publish(e,k,m,m.messageId().toString(),properties.publishConfirmTimeoutSeconds());}}
