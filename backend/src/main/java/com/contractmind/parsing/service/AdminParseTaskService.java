package com.contractmind.parsing.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.contractmind.contract.entity.ContractEntity;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.exception.ParseConflictException;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import com.contractmind.parsing.messaging.ParseTaskMessage;
import com.contractmind.parsing.messaging.ParseTaskPublisher;
import com.contractmind.parsing.vo.ParseViews;
import java.time.Instant;
import java.time.LocalDateTime;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public class AdminParseTaskService {
    private final ContractParseTaskMapper tasks;
    private final ContractMapper contracts;
    private final ParseTaskPublisher publisher;

    public AdminParseTaskService(ContractParseTaskMapper tasks, ContractMapper contracts, ParseTaskPublisher publisher) {
        this.tasks = tasks; this.contracts = contracts; this.publisher = publisher;
    }

    public Page<ContractParseTaskEntity> list(long page, long size, String status, Long contractId,
            String parserType, String messageId, LocalDateTime createdFrom, LocalDateTime createdTo) {
        var query = new LambdaQueryWrapper<ContractParseTaskEntity>()
                .eq(status != null && !status.isBlank(), ContractParseTaskEntity::getStatus, status)
                .eq(contractId != null, ContractParseTaskEntity::getContractId, contractId)
                .eq(parserType != null && !parserType.isBlank(), ContractParseTaskEntity::getParserType, parserType)
                .eq(messageId != null && !messageId.isBlank(), ContractParseTaskEntity::getMessageId, messageId)
                .ge(createdFrom != null, ContractParseTaskEntity::getCreatedAt, createdFrom)
                .le(createdTo != null, ContractParseTaskEntity::getCreatedAt, createdTo)
                .orderByDesc(ContractParseTaskEntity::getId);
        return tasks.selectPage(Page.of(Math.max(1, page), Math.min(100, Math.max(1, size))), query);
    }

    @Transactional
    public ParseViews.Start retry(Long failedTaskId) {
        ContractParseTaskEntity failed = tasks.selectById(failedTaskId);
        if (failed == null || !"FAILED".equals(failed.getStatus())) throw new ParseConflictException();
        ContractEntity contract = contracts.selectById(failed.getContractId());
        if (contract == null || contracts.markParsingIfNotRunning(contract.getId()) != 1) throw new ParseConflictException();
        UUID messageId = UUID.randomUUID();
        LocalDateTime now = LocalDateTime.now();
        var task = new ContractParseTaskEntity();
        task.setContractId(failed.getContractId()); task.setDocumentId(failed.getDocumentId());
        task.setParserType(failed.getParserType()); task.setStatus("PENDING");
        task.setMessageId(messageId.toString()); task.setRetryCount(0); task.setAttemptCount(0);
        task.setCreatedAt(now); task.setUpdatedAt(now); tasks.insert(task);
        ParseTaskMessage message = ParseTaskMessage.initial(task.getId(), task.getContractId(), task.getDocumentId(), messageId);
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override public void afterCommit() { publisher.publishMain(message); }
        });
        return new ParseViews.Start(task.getId(), task.getContractId(), "PENDING", messageId.toString(), Instant.now());
    }

    public Map<String, Long> deadSummary() {
        return Map.of(
                "failed", tasks.selectCount(new LambdaQueryWrapper<ContractParseTaskEntity>().eq(ContractParseTaskEntity::getStatus, "FAILED")),
                "retryable", tasks.selectCount(new LambdaQueryWrapper<ContractParseTaskEntity>().eq(ContractParseTaskEntity::getStatus, "FAILED").eq(ContractParseTaskEntity::getFailureType, "RETRYABLE")),
                "nonRetryable", tasks.selectCount(new LambdaQueryWrapper<ContractParseTaskEntity>().eq(ContractParseTaskEntity::getStatus, "FAILED").eq(ContractParseTaskEntity::getFailureType, "NON_RETRYABLE")));
    }
}
