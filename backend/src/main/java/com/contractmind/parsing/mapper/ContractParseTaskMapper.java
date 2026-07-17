package com.contractmind.parsing.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.contractmind.parsing.entity.ContractParseTaskEntity;
import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

@Mapper
public interface ContractParseTaskMapper extends BaseMapper<ContractParseTaskEntity> {
    @Update("""
            UPDATE contract_parse_task
            SET status='PARSING', attempt_count=attempt_count+1, worker_id=#{workerId},
                started_at=COALESCE(started_at, CURRENT_TIMESTAMP(3)), heartbeat_at=CURRENT_TIMESTAMP(3),
                next_retry_at=NULL, updated_at=CURRENT_TIMESTAMP(3)
            WHERE id=#{taskId} AND status='PENDING'
            """)
    int claim(@Param("taskId") Long taskId, @Param("workerId") String workerId);

    @Update("UPDATE contract_parse_task SET heartbeat_at=CURRENT_TIMESTAMP(3), updated_at=CURRENT_TIMESTAMP(3) WHERE id=#{taskId} AND status='PARSING'")
    int heartbeat(@Param("taskId") Long taskId);

    @Update("""
            UPDATE contract_parse_task SET status='PENDING', worker_id=NULL, heartbeat_at=NULL,
            next_retry_at=#{nextRetryAt}, failure_type='RETRYABLE', error_code=#{code},
            error_message=#{message}, updated_at=CURRENT_TIMESTAMP(3)
            WHERE id=#{taskId} AND status='PARSING'
            """)
    int markRetry(@Param("taskId") Long taskId, @Param("nextRetryAt") LocalDateTime nextRetryAt,
            @Param("code") String code, @Param("message") String message);

    @Update("""
            UPDATE contract_parse_task SET status='PENDING', worker_id=NULL, heartbeat_at=NULL,
            next_retry_at=NULL, updated_at=CURRENT_TIMESTAMP(3)
            WHERE id=#{taskId} AND status='PARSING' AND heartbeat_at < #{cutoff}
            """)
    int recoverStuck(@Param("taskId") Long taskId, @Param("cutoff") LocalDateTime cutoff);

    @Select("SELECT * FROM contract_parse_task WHERE status='PENDING' AND updated_at < #{cutoff} AND (next_retry_at IS NULL OR next_retry_at <= CURRENT_TIMESTAMP(3)) ORDER BY id LIMIT #{limit}")
    List<ContractParseTaskEntity> findPendingForRecovery(@Param("cutoff") LocalDateTime cutoff, @Param("limit") int limit);

    @Update("UPDATE contract_parse_task SET updated_at=CURRENT_TIMESTAMP(3) WHERE id=#{taskId} AND status='PENDING' AND updated_at < #{cutoff}")
    int reservePendingRecovery(@Param("taskId") Long taskId, @Param("cutoff") LocalDateTime cutoff);

    @Select("SELECT * FROM contract_parse_task WHERE status='PARSING' AND heartbeat_at < #{cutoff} ORDER BY id LIMIT #{limit}")
    List<ContractParseTaskEntity> findStuckForRecovery(@Param("cutoff") LocalDateTime cutoff, @Param("limit") int limit);
}
