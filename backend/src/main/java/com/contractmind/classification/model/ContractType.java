package com.contractmind.classification.model;

import java.util.Arrays;
import java.util.List;

public enum ContractType {
    SALES("买卖合同"),
    SERVICE("服务合同"),
    LEASE("租赁合同"),
    EMPLOYMENT("劳动合同"),
    LOAN("借款合同"),
    CONSTRUCTION("建设工程合同"),
    NDA("保密协议"),
    LICENSE("许可合同"),
    AGENCY("代理合同"),
    OTHER("其他合同");

    private final String displayName;

    ContractType(String displayName) { this.displayName = displayName; }
    public String displayName() { return displayName; }

    public static ContractType require(String code) {
        try {
            return valueOf(code == null ? "" : code.trim().toUpperCase());
        } catch (IllegalArgumentException exception) {
            throw new IllegalArgumentException("Unsupported contract type code");
        }
    }

    public static List<String> codes() {
        return Arrays.stream(values()).map(Enum::name).toList();
    }
}
