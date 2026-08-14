package com.contractmind.audit.vo;
import java.time.*;
public final class AuditViews{private AuditViews(){} public record Start(Long taskId,Long contractId,String status,String messageId,Instant acceptedAt){} public record Status(Long contractId,Long taskId,String status,String currentStage,int attemptCount,String workerId,String errorCode,String errorMessage,LocalDateTime startedAt,LocalDateTime finishedAt){} }
