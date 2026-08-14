package com.contractmind.audit.service;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.contractmind.audit.ai.AiServiceGateway;
import com.contractmind.audit.mapper.AuditTaskMapper;
import com.contractmind.contract.mapper.ContractDocumentMapper;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.graph.CrossClauseRiskAnalyzer;
import com.contractmind.parsing.ocr.OcrClient;
import com.contractmind.parsing.parser.DocxDocumentParser;
import com.contractmind.parsing.parser.PdfDocumentParser;
import com.contractmind.storage.MinioService;
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.json.JsonMapper;
import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.SimpleTransactionStatus;

class AuditExecutionIdempotencyTest {
    @Test
    void persistsActualModelVersionAndFallsBackForLegacyMetadata() throws Exception {
        var json = JsonMapper.builder().build();
        assertThat(AuditExecutionService.modelIdentity(
                json.readTree("{\"modelName\":\"Qwen\",\"modelVersion\":\"qwen-plus\"}")))
                .isEqualTo("qwen-plus");
        assertThat(AuditExecutionService.modelIdentity(json.readTree("{\"modelName\":\"Qwen\"}")))
                .isEqualTo("Qwen");
    }
    @Test
    void retryAtomicallyRemovesEveryMaterializedStageBeforeReexecution() {
        JdbcTemplate jdbc = mock(JdbcTemplate.class);
        PlatformTransactionManager manager = mock(PlatformTransactionManager.class);
        when(manager.getTransaction(any())).thenReturn(new SimpleTransactionStatus());
        AuditExecutionService service = new AuditExecutionService(
                mock(AuditTaskMapper.class), mock(ContractMapper.class), mock(ContractDocumentMapper.class),
                mock(MinioService.class), mock(PdfDocumentParser.class), mock(DocxDocumentParser.class),
                mock(OcrClient.class), mock(AiServiceGateway.class), jdbc,
                mock(CrossClauseRiskAnalyzer.class), mock(AuditVersionService.class), manager);

        service.resetForAttempt(91L);

        verify(jdbc).update("DELETE FROM audit_report WHERE audit_version_id=?", 91L);
        verify(jdbc).update("DELETE FROM contract_cross_clause_risk WHERE audit_version_id=?", 91L);
        verify(jdbc).update("DELETE FROM contract_graph_version WHERE audit_version_id=?", 91L);
        verify(jdbc).update("DELETE FROM clause_comparison_result WHERE audit_version_id=?", 91L);
        verify(jdbc).update("DELETE FROM contract_risk_result WHERE audit_version_id=?", 91L);
        verify(jdbc).update("DELETE FROM contract_element_result WHERE audit_version_id=?", 91L);
        verify(jdbc).update("DELETE FROM audit_classification_result WHERE audit_version_id=?", 91L);
        verify(jdbc).update("DELETE FROM contract_paragraph WHERE audit_version_id=?", 91L);
        verify(jdbc).update("UPDATE contract_audit_version SET status='BUILDING',model_name=NULL,prompt_version=NULL,completed_at=NULL WHERE id=? AND status<>'SUCCESS'", 91L);
    }
}
