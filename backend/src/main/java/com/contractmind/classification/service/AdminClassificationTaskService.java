package com.contractmind.classification.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.contractmind.classification.entity.ClassificationResultEntity;
import com.contractmind.classification.entity.ClassificationTaskEntity;
import com.contractmind.classification.exception.ClassificationConflictException;
import com.contractmind.classification.mapper.ClassificationResultMapper;
import com.contractmind.classification.mapper.ClassificationTaskMapper;
import com.contractmind.classification.messaging.ClassificationPublisher;
import com.contractmind.classification.messaging.ClassificationTaskMessage;
import com.contractmind.classification.vo.ClassificationViews;
import java.time.Instant;
import java.time.LocalDateTime;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public class AdminClassificationTaskService {
    private final ClassificationTaskMapper tasks;
    private final ClassificationResultMapper results;
    private final ClassificationPublisher publisher;

    public AdminClassificationTaskService(ClassificationTaskMapper tasks,
            ClassificationResultMapper results, ClassificationPublisher publisher) {
        this.tasks = tasks;
        this.results = results;
        this.publisher = publisher;
    }

    public Page<ClassificationViews.AdminTask> list(long page, long size, String status, Long contractId) {
        var query = new LambdaQueryWrapper<ClassificationTaskEntity>()
                .eq(status != null && !status.isBlank(), ClassificationTaskEntity::getStatus, status)
                .eq(contractId != null, ClassificationTaskEntity::getContractId, contractId)
                .orderByDesc(ClassificationTaskEntity::getId);
        Page<ClassificationTaskEntity> source = tasks.selectPage(
                Page.of(Math.max(1, page), Math.min(100, Math.max(1, size))), query);
        Page<ClassificationViews.AdminTask> target = Page.of(source.getCurrent(), source.getSize(), source.getTotal());
        target.setRecords(source.getRecords().stream().map(this::view).toList());
        return target;
    }

    @Transactional
    public ClassificationViews.Start retry(Long failedTaskId) {
        ClassificationTaskEntity failed = tasks.selectById(failedTaskId);
        if (failed == null || !"FAILED".equals(failed.getStatus())) {
            throw new ClassificationConflictException("Only failed classification tasks can be retried");
        }
        long running = tasks.selectCount(new QueryWrapper<ClassificationTaskEntity>()
                .eq("contract_id", failed.getContractId())
                .in("status", "PENDING", "CLASSIFYING"));
        if (running > 0) throw new ClassificationConflictException("Classification is already running");

        UUID messageId = UUID.randomUUID();
        LocalDateTime now = LocalDateTime.now();
        var task = new ClassificationTaskEntity();
        task.setContractId(failed.getContractId());
        task.setParsedContentId(failed.getParsedContentId());
        task.setStatus("PENDING");
        task.setMessageId(messageId.toString());
        task.setAttemptCount(0);
        task.setCreatedAt(now);
        task.setUpdatedAt(now);
        tasks.insert(task);
        ClassificationTaskMessage message = ClassificationTaskMessage.initial(
                task.getId(), task.getContractId(), task.getParsedContentId(), messageId);
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override public void afterCommit() { publisher.main(message); }
        });
        return new ClassificationViews.Start(task.getId(), task.getContractId(),
                "PENDING", messageId.toString(), Instant.now());
    }

    public Map<String, Long> deadSummary() {
        return Map.of(
                "failed", countFailed(null),
                "retryable", countFailed("RETRYABLE"),
                "nonRetryable", countFailed("NON_RETRYABLE"));
    }

    private long countFailed(String failureType) {
        var query = new LambdaQueryWrapper<ClassificationTaskEntity>()
                .eq(ClassificationTaskEntity::getStatus, "FAILED")
                .eq(failureType != null, ClassificationTaskEntity::getFailureType, failureType);
        return tasks.selectCount(query);
    }

    private ClassificationViews.AdminTask view(ClassificationTaskEntity task) {
        ClassificationResultEntity result = results.selectOne(
                new LambdaQueryWrapper<ClassificationResultEntity>()
                        .eq(ClassificationResultEntity::getTaskId, task.getId()));
        return new ClassificationViews.AdminTask(task.getId(), task.getContractId(), task.getStatus(),
                task.getAttemptCount(), task.getWorkerId(), result == null ? null : result.getClassifierType(),
                task.getErrorCode(), task.getErrorMessage(), task.getCreatedAt(), task.getUpdatedAt());
    }
}
