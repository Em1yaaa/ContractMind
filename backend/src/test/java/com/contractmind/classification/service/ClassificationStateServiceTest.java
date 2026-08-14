package com.contractmind.classification.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

import com.contractmind.classification.entity.ClassificationTaskEntity;
import com.contractmind.classification.mapper.ClassificationTaskMapper;
import org.junit.jupiter.api.Test;

class ClassificationStateServiceTest {
    @Test void failedReclassificationOnlyChangesTaskSoPreviousResultRemainsAvailable() {
        ClassificationTaskMapper tasks = mock(ClassificationTaskMapper.class);
        var task = new ClassificationTaskEntity(); task.setId(8L); task.setStatus("CLASSIFYING");
        when(tasks.selectById(8L)).thenReturn(task);
        new ClassificationStateService(tasks).fail(8L, "QWEN_TIMEOUT", "timeout", true);
        assertThat(task.getStatus()).isEqualTo("FAILED");
        assertThat(task.getFailureType()).isEqualTo("RETRYABLE");
        verify(tasks).updateById(task);
    }
}
