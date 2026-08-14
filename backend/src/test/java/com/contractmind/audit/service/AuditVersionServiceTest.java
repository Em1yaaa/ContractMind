package com.contractmind.audit.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.PreparedStatementCreator;
import org.springframework.jdbc.support.KeyHolder;

class AuditVersionServiceTest {
    private final JdbcTemplate jdbc = mock(JdbcTemplate.class);
    private final AuditVersionService service = new AuditVersionService(jdbc);

    @Test
    @SuppressWarnings("unchecked")
    void messageRetryReusesTheExistingTaskVersion() {
        when(jdbc.query(anyString(), any(RowMapper.class), anyLong())).thenReturn(List.of(91L));
        assertThat(service.getOrCreate(4L, 1L)).isEqualTo(91L);
    }

    @Test
    @SuppressWarnings("unchecked")
    void concurrentTaskUniqueConflictReloadsTheWinningVersion() {
        when(jdbc.query(anyString(), any(RowMapper.class), anyLong()))
                .thenReturn(List.of(), List.of(), List.of(91L));
        when(jdbc.queryForObject(anyString(), org.mockito.ArgumentMatchers.eq(Long.class), anyLong()))
                .thenReturn(4L);
        when(jdbc.queryForObject(anyString(), org.mockito.ArgumentMatchers.eq(Integer.class), anyLong()))
                .thenReturn(2);
        doThrow(new DuplicateKeyException("Duplicate entry '1' for key 'uk_audit_version_task'"))
                .when(jdbc).update(any(PreparedStatementCreator.class), any(KeyHolder.class));

        assertThat(service.getOrCreate(4L, 1L)).isEqualTo(91L);
    }

    @Test
    @SuppressWarnings("unchecked")
    void unrelatedDuplicateKeyIsNeverIgnored() {
        when(jdbc.query(anyString(), any(RowMapper.class), anyLong())).thenReturn(List.of(), List.of());
        when(jdbc.queryForObject(anyString(), org.mockito.ArgumentMatchers.eq(Long.class), anyLong()))
                .thenReturn(4L);
        when(jdbc.queryForObject(anyString(), org.mockito.ArgumentMatchers.eq(Integer.class), anyLong()))
                .thenReturn(2);
        DuplicateKeyException other = new DuplicateKeyException(
                "Duplicate entry '4-2' for key 'uk_audit_version_contract_no'");
        doThrow(other).when(jdbc).update(any(PreparedStatementCreator.class), any(KeyHolder.class));

        assertThatThrownBy(() -> service.getOrCreate(4L, 1L)).isSameAs(other);
    }

    @Test
    void onlyTheTaskUniqueIndexIsClassifiedAsAReusableRace() {
        assertThat(AuditVersionService.isTaskVersionConflict(new DuplicateKeyException(
                "Duplicate entry '1' for key 'uk_audit_version_task'"))).isTrue();
        assertThat(AuditVersionService.isTaskVersionConflict(new DuplicateKeyException(
                "Duplicate entry '4-2' for key 'uk_audit_version_contract_no'"))).isFalse();
    }

    @Test
    @SuppressWarnings("unchecked")
    void distinctReauditTasksAllocateDistinctVersions() {
        when(jdbc.query(anyString(), any(RowMapper.class), anyLong())).thenReturn(List.of());
        when(jdbc.queryForObject(anyString(), org.mockito.ArgumentMatchers.eq(Long.class), anyLong()))
                .thenReturn(4L);
        when(jdbc.queryForObject(anyString(), org.mockito.ArgumentMatchers.eq(Integer.class), anyLong()))
                .thenReturn(1, 2);
        AtomicLong ids = new AtomicLong(91L);
        org.mockito.Mockito.doAnswer(invocation -> {
            KeyHolder key = invocation.getArgument(1);
            key.getKeyList().add(Map.of("GENERATED_KEY", ids.getAndIncrement()));
            return 1;
        }).when(jdbc).update(any(PreparedStatementCreator.class), any(KeyHolder.class));

        assertThat(service.getOrCreate(4L, 7L)).isEqualTo(91L);
        assertThat(service.getOrCreate(4L, 8L)).isEqualTo(92L);
    }
}
