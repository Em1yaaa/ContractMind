package com.contractmind.audit.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import java.time.LocalDateTime;

@TableName("contract_audit_task")
public class AuditTaskEntity {
    @TableId(type = IdType.AUTO) private Long id;
    private Long contractId; private Long documentId; private String status; private String currentStage;
    private String messageId; private Integer attemptCount; private LocalDateTime nextRetryAt;
    private LocalDateTime heartbeatAt; private String workerId; private String failureType;
    private String errorCode; private String errorMessage; private LocalDateTime startedAt;
    private LocalDateTime finishedAt; private LocalDateTime createdAt; private LocalDateTime updatedAt;
    public Long getId(){return id;} public void setId(Long v){id=v;} public Long getContractId(){return contractId;} public void setContractId(Long v){contractId=v;}
    public Long getDocumentId(){return documentId;} public void setDocumentId(Long v){documentId=v;} public String getStatus(){return status;} public void setStatus(String v){status=v;}
    public String getCurrentStage(){return currentStage;} public void setCurrentStage(String v){currentStage=v;} public String getMessageId(){return messageId;} public void setMessageId(String v){messageId=v;}
    public Integer getAttemptCount(){return attemptCount;} public void setAttemptCount(Integer v){attemptCount=v;} public LocalDateTime getNextRetryAt(){return nextRetryAt;} public void setNextRetryAt(LocalDateTime v){nextRetryAt=v;}
    public LocalDateTime getHeartbeatAt(){return heartbeatAt;} public void setHeartbeatAt(LocalDateTime v){heartbeatAt=v;} public String getWorkerId(){return workerId;} public void setWorkerId(String v){workerId=v;}
    public String getFailureType(){return failureType;} public void setFailureType(String v){failureType=v;} public String getErrorCode(){return errorCode;} public void setErrorCode(String v){errorCode=v;}
    public String getErrorMessage(){return errorMessage;} public void setErrorMessage(String v){errorMessage=v;} public LocalDateTime getStartedAt(){return startedAt;} public void setStartedAt(LocalDateTime v){startedAt=v;}
    public LocalDateTime getFinishedAt(){return finishedAt;} public void setFinishedAt(LocalDateTime v){finishedAt=v;} public LocalDateTime getCreatedAt(){return createdAt;} public void setCreatedAt(LocalDateTime v){createdAt=v;}
    public LocalDateTime getUpdatedAt(){return updatedAt;} public void setUpdatedAt(LocalDateTime v){updatedAt=v;}
}
