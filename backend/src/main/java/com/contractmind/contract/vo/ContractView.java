package com.contractmind.contract.vo;

import java.time.LocalDateTime;

public record ContractView(Long id, Long ownerUserId, String contractName, String contractType,
        String status, String riskLevel, LocalDateTime createdAt, LocalDateTime updatedAt, DocumentView document) {
}
