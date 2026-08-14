package com.contractmind.classification.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import com.contractmind.classification.entity.ClassificationTaskEntity;
import com.contractmind.classification.mapper.ClassificationResultMapper;
import com.contractmind.classification.mapper.ClassificationTaskMapper;
import com.contractmind.classification.messaging.ClassificationPublisher;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.support.TransactionSynchronizationManager;

class AdminClassificationTaskServiceTest {
    @Test void retryCreatesANewTaskAndPublishesOnlyAfterCommit() {
        ClassificationTaskMapper tasks = mock(ClassificationTaskMapper.class);
        ClassificationPublisher publisher = mock(ClassificationPublisher.class);
        var failed = new ClassificationTaskEntity(); failed.setId(3L); failed.setContractId(1L);
        failed.setParsedContentId(9L); failed.setStatus("FAILED");
        when(tasks.selectById(3L)).thenReturn(failed); when(tasks.selectCount(any())).thenReturn(0L);
        doAnswer(invocation -> { invocation.<ClassificationTaskEntity>getArgument(0).setId(4L); return 1; })
                .when(tasks).insert(any(ClassificationTaskEntity.class));
        var service = new AdminClassificationTaskService(tasks, mock(ClassificationResultMapper.class), publisher);

        TransactionSynchronizationManager.initSynchronization();
        try {
            var accepted = service.retry(3L);
            assertThat(accepted.taskId()).isEqualTo(4L);
            verifyNoInteractions(publisher);
            TransactionSynchronizationManager.getSynchronizations().forEach(sync -> sync.afterCommit());
            verify(publisher).main(argThat(message -> message.taskId().equals(4L)));
        } finally {
            TransactionSynchronizationManager.clearSynchronization();
        }
    }
}
