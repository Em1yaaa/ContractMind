package com.contractmind.classification.model;

import java.math.BigDecimal;
import java.util.List;

public record ClassificationDecision(ContractType type, BigDecimal confidence,
        String classifierType, String classifierVersion, String reasoningSummary,
        List<Evidence> evidence) {
    public record Evidence(String keyword, String excerpt, int weight, String source) {}
}
