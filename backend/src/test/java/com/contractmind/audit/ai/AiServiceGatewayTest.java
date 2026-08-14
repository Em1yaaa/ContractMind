package com.contractmind.audit.ai;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class AiServiceGatewayTest {
    @Test
    void normalizesQwenFailuresForTheAuditApi() {
        assertThat(AiServiceGateway.normalizeErrorCode("QWEN_AUTH_MISSING", 503))
                .isEqualTo("LLM_NOT_CONFIGURED");
        assertThat(AiServiceGateway.normalizeErrorCode("QWEN_AUTH_FAILED", 502))
                .isEqualTo("LLM_AUTHENTICATION_FAILED");
        assertThat(AiServiceGateway.normalizeErrorCode("QWEN_RATE_LIMITED", 503))
                .isEqualTo("LLM_RATE_LIMITED");
        assertThat(AiServiceGateway.normalizeErrorCode("QWEN_TIMEOUT", 504))
                .isEqualTo("LLM_TIMEOUT");
        assertThat(AiServiceGateway.normalizeErrorCode("QWEN_INVALID_JSON", 502))
                .isEqualTo("QWEN_INVALID_JSON");
        assertThat(AiServiceGateway.normalizeErrorCode("QWEN_UPSTREAM_ERROR", 503))
                .isEqualTo("LLM_SERVICE_UNAVAILABLE");
    }
}
