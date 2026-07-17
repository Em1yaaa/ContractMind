package com.contractmind.parsing.service;

import com.contractmind.contract.entity.ContractEntity;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import java.time.LocalDateTime;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ParseTaskStateService {
    private final ContractParseTaskMapper tasks;
    private final ContractMapper contracts;

    public ParseTaskStateService(ContractParseTaskMapper tasks, ContractMapper contracts) {
        this.tasks = tasks; this.contracts = contracts;
    }

    @Transactional
    public void scheduleRetry(Long taskId, ParseFailureClassifier.Failure failure, LocalDateTime nextRetryAt) {
        tasks.markRetry(taskId, nextRetryAt, failure.code(), failure.message());
    }

    @Transactional
    public void failFinally(Long taskId, ParseFailureClassifier.Failure failure) {
        ContractParseTaskEntity task = tasks.selectById(taskId);
        if (task == null || "SUCCESS".equals(task.getStatus())) return;
        LocalDateTime now = LocalDateTime.now();
        task.setStatus("FAILED");
        task.setFailureType(failure.retryable() ? "RETRYABLE" : "NON_RETRYABLE");
        task.setErrorCode(failure.code());
        task.setErrorMessage(failure.message());
        task.setFinishedAt(now);
        task.setUpdatedAt(now);
        tasks.updateById(task);
        ContractEntity contract = contracts.selectById(task.getContractId());
        if (contract != null) {
            contract.setStatus("PARSE_FAILED");
            contract.setUpdatedAt(now);
            contracts.updateById(contract);
        }
    }
}
