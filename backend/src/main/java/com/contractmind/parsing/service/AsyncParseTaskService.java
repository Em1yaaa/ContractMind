package com.contractmind.parsing.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.contractmind.contract.entity.ContractDocumentEntity;
import com.contractmind.contract.entity.ContractEntity;
import com.contractmind.contract.exception.ContractNotFoundException;
import com.contractmind.contract.mapper.ContractDocumentMapper;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.exception.ParseConflictException;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import com.contractmind.parsing.messaging.ParseTaskMessage;
import com.contractmind.parsing.messaging.ParseTaskPublisher;
import com.contractmind.parsing.model.ParserType;
import com.contractmind.parsing.vo.ParseViews;
import com.contractmind.security.AuthenticatedUser;
import java.time.Instant;
import java.time.LocalDateTime;
import java.util.Locale;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public class AsyncParseTaskService {
    private final ContractMapper contracts;
    private final ContractDocumentMapper documents;
    private final ContractParseTaskMapper tasks;
    private final ParseTaskPublisher publisher;

    public AsyncParseTaskService(ContractMapper contracts, ContractDocumentMapper documents,
            ContractParseTaskMapper tasks, ParseTaskPublisher publisher) {
        this.contracts = contracts;
        this.documents = documents;
        this.tasks = tasks;
        this.publisher = publisher;
    }

    @Transactional
    public ParseViews.Start submit(AuthenticatedUser user, Long contractId) {
        ContractEntity contract = accessible(user, contractId);
        ContractDocumentEntity document = document(contractId);
        ParserType parserType = parserType(document.getFileExtension());
        if (contracts.markParsingIfNotRunning(contractId) != 1) throw new ParseConflictException();

        UUID messageId = UUID.randomUUID();
        LocalDateTime now = LocalDateTime.now();
        var task = new ContractParseTaskEntity();
        task.setContractId(contractId);
        task.setDocumentId(document.getId());
        task.setStatus("PENDING");
        task.setParserType(parserType.name());
        task.setMessageId(messageId.toString());
        task.setRetryCount(0);
        task.setAttemptCount(0);
        task.setCreatedAt(now);
        task.setUpdatedAt(now);
        tasks.insert(task);

        ParseTaskMessage message = ParseTaskMessage.initial(task.getId(), contractId, document.getId(), messageId);
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override public void afterCommit() { publisher.publishMain(message); }
        });
        return new ParseViews.Start(task.getId(), contractId, "PENDING", messageId.toString(), Instant.now());
    }

    private ContractEntity accessible(AuthenticatedUser user, Long id) {
        ContractEntity contract = contracts.selectById(id);
        if (contract == null || (!"ADMIN".equals(user.roleCode()) && !user.id().equals(contract.getOwnerUserId()))) {
            throw new ContractNotFoundException();
        }
        return contract;
    }

    private ContractDocumentEntity document(Long contractId) {
        ContractDocumentEntity value = documents.selectOne(new LambdaQueryWrapper<ContractDocumentEntity>()
                .eq(ContractDocumentEntity::getContractId, contractId));
        if (value == null) throw new ContractNotFoundException();
        return value;
    }

    private ParserType parserType(String extension) {
        return switch (extension.toLowerCase(Locale.ROOT)) {
            case "pdf" -> ParserType.PDFBOX;
            case "docx" -> ParserType.POI;
            case "jpg", "jpeg", "png" -> ParserType.PADDLE_OCR;
            default -> throw new IllegalArgumentException("Unsupported parser type");
        };
    }
}
