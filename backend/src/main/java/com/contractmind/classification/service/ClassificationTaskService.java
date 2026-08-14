package com.contractmind.classification.service;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.contractmind.classification.config.ClassificationProperties;
import com.contractmind.classification.entity.ClassificationResultEntity;
import com.contractmind.classification.entity.ClassificationTaskEntity;
import com.contractmind.classification.exception.ClassificationConflictException;
import com.contractmind.classification.mapper.ClassificationResultMapper;
import com.contractmind.classification.mapper.ClassificationTaskMapper;
import com.contractmind.classification.messaging.ClassificationPublisher;
import com.contractmind.classification.messaging.ClassificationTaskMessage;
import com.contractmind.classification.model.ContractType;
import com.contractmind.classification.vo.ClassificationViews;
import com.contractmind.contract.entity.ContractEntity;
import com.contractmind.contract.exception.ContractNotFoundException;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.parsing.entity.ContractParsedContentEntity;
import com.contractmind.parsing.mapper.ContractParsedContentMapper;
import com.contractmind.security.AuthenticatedUser;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public class ClassificationTaskService {
    private final ContractMapper contracts;
    private final ContractParsedContentMapper contents;
    private final ClassificationTaskMapper tasks;
    private final ClassificationResultMapper results;
    private final ClassificationPublisher publisher;
    private final ObjectMapper json;
    private final ClassificationProperties properties;

    public ClassificationTaskService(ContractMapper contracts, ContractParsedContentMapper contents,
            ClassificationTaskMapper tasks, ClassificationResultMapper results,
            ClassificationPublisher publisher, ObjectMapper json, ClassificationProperties properties) {
        this.contracts = contracts;
        this.contents = contents;
        this.tasks = tasks;
        this.results = results;
        this.publisher = publisher;
        this.json = json;
        this.properties = properties;
    }

    @Transactional
    public ClassificationViews.Start submit(AuthenticatedUser user, Long contractId) {
        ContractEntity contract = accessible(user, contractId);
        if (!"PARSED".equals(contract.getStatus())) {
            throw new ClassificationConflictException(
                    "Contract must be parsed successfully before classification");
        }
        ContractParsedContentEntity content = contents.selectOne(
                new QueryWrapper<ContractParsedContentEntity>().eq("contract_id", contractId));
        if (content == null) throw new ClassificationConflictException("Parsed content is unavailable");
        long running = tasks.selectCount(new QueryWrapper<ClassificationTaskEntity>()
                .eq("contract_id", contractId).in("status", List.of("PENDING", "CLASSIFYING")));
        if (running > 0) throw new ClassificationConflictException("Classification is already running");

        UUID messageId = UUID.randomUUID();
        LocalDateTime now = LocalDateTime.now();
        var task = new ClassificationTaskEntity();
        task.setContractId(contractId);
        task.setParsedContentId(content.getId());
        task.setStatus("PENDING");
        task.setMessageId(messageId.toString());
        task.setAttemptCount(0);
        task.setCreatedAt(now);
        task.setUpdatedAt(now);
        tasks.insert(task);
        var message = ClassificationTaskMessage.initial(task.getId(), contractId, content.getId(), messageId);
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override public void afterCommit() { publisher.main(message); }
        });
        return new ClassificationViews.Start(task.getId(), contractId, "PENDING",
                messageId.toString(), Instant.now());
    }

    public ClassificationViews.Status status(AuthenticatedUser user, Long contractId) {
        accessible(user, contractId);
        return new ClassificationViews.Status(contractId, taskView(latest(contractId)),
                resultView(findResult(contractId)));
    }

    public ClassificationViews.Result result(AuthenticatedUser user, Long contractId) {
        accessible(user, contractId);
        ClassificationResultEntity result = findResult(contractId);
        if (result == null) throw new ContractNotFoundException();
        return resultView(result);
    }

    @Transactional
    public ClassificationViews.Result correct(AuthenticatedUser user, Long contractId,
            ClassificationViews.Correction request) {
        ContractEntity contract = accessible(user, contractId);
        if (!"PARSED".equals(contract.getStatus())) {
            throw new ClassificationConflictException("Contract must be parsed before manual correction");
        }
        ContractType type = ContractType.require(request.typeCode());
        if (request.correctionReason() == null || request.correctionReason().isBlank()) {
            throw new IllegalArgumentException("correctionReason is required");
        }
        ClassificationResultEntity result = findResult(contractId);
        if (result == null) {
            throw new ClassificationConflictException("No machine classification result is available to correct");
        }
        LocalDateTime now = LocalDateTime.now();
        result.setTypeCode(type.name());
        result.setTypeName(type.displayName());
        result.setConfidence(BigDecimal.ONE);
        result.setClassifierType("MANUAL");
        result.setClassifierVersion("manual-v1");
        result.setReasoningSummary(request.correctionReason().substring(
                0, Math.min(1000, request.correctionReason().length())));
        result.setEvidenceJson("[]");
        result.setManuallyCorrected(true);
        result.setCorrectedBy(user.id());
        result.setCorrectedAt(now);
        result.setUpdatedAt(now);
        results.updateById(result);
        contract.setContractType(type.name());
        contracts.updateById(contract);
        return resultView(result);
    }

    private ContractEntity accessible(AuthenticatedUser user, Long contractId) {
        ContractEntity contract = contracts.selectById(contractId);
        if (contract == null || (!"ADMIN".equals(user.roleCode())
                && !user.id().equals(contract.getOwnerUserId()))) throw new ContractNotFoundException();
        return contract;
    }

    private ClassificationTaskEntity latest(Long contractId) {
        return tasks.selectOne(new QueryWrapper<ClassificationTaskEntity>()
                .eq("contract_id", contractId).orderByDesc("id").last("LIMIT 1"));
    }

    private ClassificationResultEntity findResult(Long contractId) {
        return results.selectOne(new QueryWrapper<ClassificationResultEntity>()
                .eq("contract_id", contractId));
    }

    private ClassificationViews.Task taskView(ClassificationTaskEntity task) {
        if (task == null) return null;
        return new ClassificationViews.Task(task.getId(), task.getStatus(),
                Optional.ofNullable(task.getAttemptCount()).orElse(0), properties.maxAttempts(),
                task.getMessageId(), task.getWorkerId(), task.getHeartbeatAt(), task.getNextRetryAt(),
                task.getFinishedAt(), task.getErrorCode(), task.getErrorMessage());
    }

    private ClassificationViews.Result resultView(ClassificationResultEntity result) {
        if (result == null) return null;
        List<Map<String, Object>> evidence;
        try {
            evidence = result.getEvidenceJson() == null ? List.of()
                    : json.readValue(result.getEvidenceJson(), new TypeReference<>() {});
        } catch (Exception ignored) {
            evidence = List.of();
        }
        return new ClassificationViews.Result(result.getTypeCode(), result.getTypeName(),
                result.getConfidence(), result.getClassifierType(), result.getClassifierVersion(),
                result.getReasoningSummary(), evidence, Boolean.TRUE.equals(result.getManuallyCorrected()),
                result.getCorrectedBy(), result.getCorrectedAt());
    }
}
