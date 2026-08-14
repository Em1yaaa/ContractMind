package com.contractmind.audit.messaging;
import java.time.Instant; import java.util.UUID;
public record AuditTaskMessage(int schemaVersion,UUID messageId,Long taskId,Long contractId,Long documentId,int attempt,Instant createdAt){
 public static AuditTaskMessage initial(Long taskId,Long contractId,Long documentId,UUID messageId){return new AuditTaskMessage(1,messageId,taskId,contractId,documentId,0,Instant.now());}
 public AuditTaskMessage nextAttempt(){return new AuditTaskMessage(schemaVersion,messageId,taskId,contractId,documentId,attempt+1,createdAt);}
}
