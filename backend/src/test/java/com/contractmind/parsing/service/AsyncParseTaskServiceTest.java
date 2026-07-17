package com.contractmind.parsing.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import com.contractmind.contract.entity.ContractDocumentEntity;
import com.contractmind.contract.entity.ContractEntity;
import com.contractmind.contract.mapper.ContractDocumentMapper;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import com.contractmind.parsing.messaging.ParseTaskPublisher;
import com.contractmind.security.AuthenticatedUser;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.support.TransactionSynchronizationManager;

class AsyncParseTaskServiceTest {
    @AfterEach void clean() { if (TransactionSynchronizationManager.isSynchronizationActive()) TransactionSynchronizationManager.clearSynchronization(); }

    @Test void createsPendingTaskAndPublishesOnlyAfterCommit() {
        ContractMapper contracts = mock(ContractMapper.class); ContractDocumentMapper documents = mock(ContractDocumentMapper.class);
        ContractParseTaskMapper tasks = mock(ContractParseTaskMapper.class); ParseTaskPublisher publisher = mock(ParseTaskPublisher.class);
        var contract = new ContractEntity(); contract.setId(1L); contract.setOwnerUserId(2L); contract.setStatus("UPLOADED");
        var document = new ContractDocumentEntity(); document.setId(3L); document.setContractId(1L); document.setFileExtension("pdf");
        when(contracts.selectById(1L)).thenReturn(contract); when(contracts.markParsingIfNotRunning(1L)).thenReturn(1);
        when(documents.selectOne(any())).thenReturn(document);
        when(tasks.insert(any(ContractParseTaskEntity.class))).thenAnswer(invocation -> { ((ContractParseTaskEntity) invocation.getArgument(0)).setId(10L); return 1; });
        TransactionSynchronizationManager.initSynchronization();
        var result = new AsyncParseTaskService(contracts, documents, tasks, publisher)
                .submit(new AuthenticatedUser(2L, "u", "x", "U", "USER", true), 1L);
        assertThat(result.status()).isEqualTo("PENDING");
        verifyNoInteractions(publisher);
        TransactionSynchronizationManager.getSynchronizations().forEach(synchronization -> synchronization.afterCommit());
        verify(publisher).publishMain(any());
    }
}
