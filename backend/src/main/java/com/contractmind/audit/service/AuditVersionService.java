package com.contractmind.audit.service;

import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Owns the invariant that one audit task has exactly one audit version. */
@Service
public class AuditVersionService {
    private static final String TASK_UNIQUE_KEY = "uk_audit_version_task";
    private final JdbcTemplate jdbc;

    public AuditVersionService(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    @Transactional
    public Long getOrCreate(Long contractId, Long taskId) {
        Long existing = findByTaskId(taskId);
        if (existing != null) return existing;
        jdbc.queryForObject("SELECT id FROM contract WHERE id=? FOR UPDATE", Long.class, contractId);
        existing = findByTaskId(taskId);
        if (existing != null) return existing;
        Integer versionNo = jdbc.queryForObject(
                "SELECT COALESCE(MAX(version_no),0)+1 FROM contract_audit_version WHERE contract_id=?",
                Integer.class, contractId);
        try {
            return insert(contractId, taskId, versionNo);
        } catch (DuplicateKeyException conflict) {
            if (!isTaskVersionConflict(conflict)) throw conflict;
            Long winner = findByTaskId(taskId);
            if (winner == null) throw conflict;
            return winner;
        }
    }

    Long findByTaskId(Long taskId) {
        List<Long> ids = jdbc.query("SELECT id FROM contract_audit_version WHERE task_id=?",
                (resultSet, rowNum) -> resultSet.getLong(1), taskId);
        return ids.isEmpty() ? null : ids.get(0);
    }

    static boolean isTaskVersionConflict(DuplicateKeyException conflict) {
        Throwable current = conflict;
        while (current != null) {
            if (current.getMessage() != null && current.getMessage().contains(TASK_UNIQUE_KEY)) return true;
            current = current.getCause();
        }
        return false;
    }

    private Long insert(Long contractId, Long taskId, Integer versionNo) {
        GeneratedKeyHolder key = new GeneratedKeyHolder();
        jdbc.update(connection -> {
            PreparedStatement statement = connection.prepareStatement(
                    "INSERT INTO contract_audit_version(contract_id,task_id,version_no,status) VALUES(?,?,?,'BUILDING')",
                    Statement.RETURN_GENERATED_KEYS);
            statement.setObject(1, contractId);
            statement.setObject(2, taskId);
            statement.setObject(3, versionNo);
            return statement;
        }, key);
        return Objects.requireNonNull(key.getKey(), "Database did not return an audit version id").longValue();
    }
}
