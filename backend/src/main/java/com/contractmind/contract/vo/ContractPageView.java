package com.contractmind.contract.vo;

import java.util.List;

public record ContractPageView(List<ContractView> records, long total, long page, long size) {
}
