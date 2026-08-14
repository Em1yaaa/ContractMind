package com.contractmind.classification.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import com.contractmind.classification.config.ClassificationProperties;
import com.contractmind.classification.entity.ClassificationResultEntity;
import com.contractmind.classification.entity.ClassificationTaskEntity;
import com.contractmind.classification.exception.ClassificationConflictException;
import com.contractmind.classification.mapper.ClassificationResultMapper;
import com.contractmind.classification.mapper.ClassificationTaskMapper;
import com.contractmind.classification.messaging.ClassificationPublisher;
import com.contractmind.classification.vo.ClassificationViews;
import com.contractmind.contract.entity.ContractEntity;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.parsing.entity.ContractParsedContentEntity;
import com.contractmind.parsing.mapper.ContractParsedContentMapper;
import com.contractmind.security.AuthenticatedUser;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ClassificationTaskServiceTest {
    ContractMapper contracts = mock(ContractMapper.class);
    ContractParsedContentMapper contents = mock(ContractParsedContentMapper.class);
    ClassificationTaskMapper tasks = mock(ClassificationTaskMapper.class);
    ClassificationResultMapper results = mock(ClassificationResultMapper.class);
    ClassificationPublisher publisher = mock(ClassificationPublisher.class);
    ClassificationTaskService service;
    AuthenticatedUser owner = new AuthenticatedUser(5L, "owner", "x", "Owner", "USER", true);

    @BeforeEach void setUp() {
        service = new ClassificationTaskService(contracts, contents, tasks, results, publisher,
                new ObjectMapper(), new ClassificationProperties(3, 30000, 300, 60000, true,
                false, new BigDecimal("0.55"), true, "http://localhost:8000"));
    }

    @Test void unparsedContractCannotBeClassified() {
        when(contracts.selectById(1L)).thenReturn(contract("UPLOADED"));
        assertThatThrownBy(() -> service.submit(owner, 1L)).isInstanceOf(ClassificationConflictException.class);
        verifyNoInteractions(contents);
    }

    @Test void runningTaskRejectsDuplicateSubmission() {
        when(contracts.selectById(1L)).thenReturn(contract("PARSED"));
        var content = new ContractParsedContentEntity(); content.setId(9L); content.setContractId(1L);
        when(contents.selectOne(any())).thenReturn(content);
        when(tasks.selectCount(any())).thenReturn(1L);
        assertThatThrownBy(() -> service.submit(owner, 1L)).isInstanceOf(ClassificationConflictException.class);
    }

    @Test void ownerCanCorrectClassificationAndMachineTaskHistoryIsUntouched() {
        when(contracts.selectById(1L)).thenReturn(contract("PARSED"));
        var old = new ClassificationResultEntity(); old.setId(3L); old.setContractId(1L); old.setTaskId(8L);
        when(results.selectOne(any())).thenReturn(old);
        var view = service.correct(owner, 1L, new ClassificationViews.Correction("NDA", "Confirmed by legal team"));
        assertThat(view.classifierType()).isEqualTo("MANUAL");
        assertThat(old.getTaskId()).isEqualTo(8L);
        assertThat(old.getCorrectedBy()).isEqualTo(5L);
        verify(results).updateById(old);
        verifyNoInteractions(publisher);
    }

    @Test void nonOwnerCannotReadClassification() {
        when(contracts.selectById(1L)).thenReturn(contract("PARSED"));
        var stranger = new AuthenticatedUser(6L, "other", "x", "Other", "USER", true);
        assertThatThrownBy(() -> service.status(stranger, 1L)).isInstanceOf(RuntimeException.class);
    }

    private ContractEntity contract(String status) {
        var contract = new ContractEntity(); contract.setId(1L); contract.setOwnerUserId(5L);
        contract.setStatus(status); return contract;
    }
}
