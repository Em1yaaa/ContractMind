package com.contractmind.audit.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.contractmind.audit.entity.AuditTaskEntity;
import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.*;

@Mapper
public interface AuditTaskMapper extends BaseMapper<AuditTaskEntity> {
    @Select("SELECT COUNT(*) FROM contract_audit_task WHERE contract_id=#{contractId} AND status IN ('PENDING','RUNNING','RETRY_WAIT')")
    long countRunning(@Param("contractId") Long contractId);
    @Update("""
        UPDATE contract_audit_task SET status='RUNNING', current_stage='PARSING',
        attempt_count=attempt_count+1, worker_id=#{workerId}, heartbeat_at=CURRENT_TIMESTAMP(3),
        started_at=COALESCE(started_at,CURRENT_TIMESTAMP(3)), next_retry_at=NULL
        WHERE id=#{id} AND status IN ('PENDING','RETRY_WAIT') AND (next_retry_at IS NULL OR next_retry_at<=CURRENT_TIMESTAMP(3))
        """) int claim(@Param("id") Long id,@Param("workerId") String workerId);
    @Update("UPDATE contract_audit_task SET current_stage=#{stage},heartbeat_at=CURRENT_TIMESTAMP(3),updated_at=CURRENT_TIMESTAMP(3) WHERE id=#{id} AND status='RUNNING'")
    int heartbeat(@Param("id")Long id,@Param("stage")String stage);
    @Update("UPDATE contract_audit_task SET status='SUCCESS',current_stage='COMPLETED',finished_at=CURRENT_TIMESTAMP(3),heartbeat_at=CURRENT_TIMESTAMP(3),error_code=NULL,error_message=NULL,failure_type=NULL WHERE id=#{id} AND status='RUNNING'")
    int succeed(@Param("id")Long id);
    @Update("UPDATE contract_audit_task SET status='RETRY_WAIT',failure_type='RETRYABLE',error_code=#{code},error_message=#{message},next_retry_at=#{retryAt},worker_id=NULL,heartbeat_at=NULL WHERE id=#{id} AND status='RUNNING'")
    int retry(@Param("id")Long id,@Param("code")String code,@Param("message")String message,@Param("retryAt")LocalDateTime retryAt);
    @Update("UPDATE contract_audit_task SET status='FAILED',failure_type=#{failureType},error_code=#{code},error_message=#{message},finished_at=CURRENT_TIMESTAMP(3) WHERE id=#{id} AND status<>'SUCCESS'")
    int fail(@Param("id")Long id,@Param("failureType")String failureType,@Param("code")String code,@Param("message")String message);
    @Select("SELECT * FROM contract_audit_task WHERE status IN ('PENDING','RETRY_WAIT') AND updated_at<#{cutoff} AND (next_retry_at IS NULL OR next_retry_at<=CURRENT_TIMESTAMP(3)) ORDER BY id LIMIT #{limit}")
    List<AuditTaskEntity> pending(@Param("cutoff")LocalDateTime cutoff,@Param("limit")int limit);
    @Select("SELECT * FROM contract_audit_task WHERE status='RUNNING' AND heartbeat_at<#{cutoff} ORDER BY id LIMIT #{limit}")
    List<AuditTaskEntity> stuck(@Param("cutoff")LocalDateTime cutoff,@Param("limit")int limit);
    @Update("UPDATE contract_audit_task SET status='RETRY_WAIT',worker_id=NULL,heartbeat_at=NULL,next_retry_at=CURRENT_TIMESTAMP(3),error_code='AUDIT_STUCK_TIMEOUT',error_message='Audit worker heartbeat timed out' WHERE id=#{id} AND status='RUNNING' AND heartbeat_at<#{cutoff}")
    int recoverStuck(@Param("id")Long id,@Param("cutoff")LocalDateTime cutoff);
}
