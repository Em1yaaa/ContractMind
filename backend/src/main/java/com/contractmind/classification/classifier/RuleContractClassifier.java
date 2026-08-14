package com.contractmind.classification.classifier;

import com.contractmind.classification.model.ClassificationDecision;
import com.contractmind.classification.model.ContractType;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Component;

@Component
public class RuleContractClassifier {
    private static final String VERSION = "rule-v1";
    private static final Map<ContractType, Map<String, Integer>> RULES = Map.of(
            ContractType.SALES, Map.of("买卖", 5, "卖方", 3, "买方", 3, "货物", 2, "价款", 2),
            ContractType.SERVICE, Map.of("服务合同", 5, "服务方", 3, "服务费", 3, "服务内容", 2, "验收", 1),
            ContractType.LEASE, Map.of("租赁", 5, "出租方", 3, "承租方", 3, "租金", 3, "租赁期限", 2),
            ContractType.EMPLOYMENT, Map.of("劳动合同", 6, "用人单位", 3, "劳动者", 3, "工资", 2, "试用期", 2),
            ContractType.LOAN, Map.of("借款", 5, "贷款人", 3, "借款人", 3, "利率", 3, "还款", 2),
            ContractType.CONSTRUCTION, Map.of("建设工程", 6, "发包人", 3, "承包人", 3, "工程款", 3, "竣工", 2),
            ContractType.NDA, Map.of("保密协议", 6, "保密义务", 4, "保密信息", 3, "泄密", 2, "商业秘密", 3),
            ContractType.LICENSE, Map.of("许可", 5, "许可方", 3, "被许可方", 3, "知识产权", 2, "授权范围", 2),
            ContractType.AGENCY, Map.of("代理", 5, "委托人", 3, "代理人", 3, "代理权限", 3, "佣金", 2));

    public ClassificationDecision classify(String title, String cleanText) {
        String safeTitle = title == null ? "" : title;
        String body = cleanText == null ? "" : cleanText.substring(0, Math.min(cleanText.length(), 20_000));
        String text = safeTitle + "\n" + body;
        Map<ContractType, Integer> scores = new EnumMap<>(ContractType.class);
        List<ClassificationDecision.Evidence> matches = new ArrayList<>();
        for (var rule : RULES.entrySet()) {
            int score = 0;
            for (var keyword : rule.getValue().entrySet()) {
                if (text.contains(keyword.getKey())) {
                    int weight = keyword.getValue() + (safeTitle.contains(keyword.getKey()) ? 2 : 0);
                    score += weight;
                    matches.add(new ClassificationDecision.Evidence(keyword.getKey(),
                            excerpt(text, keyword.getKey()), weight, rule.getKey().name()));
                }
            }
            scores.put(rule.getKey(), score);
        }
        var sorted = scores.entrySet().stream()
                .sorted(Map.Entry.<ContractType, Integer>comparingByValue().reversed()).toList();
        var best = sorted.get(0);
        int second = sorted.size() > 1 ? sorted.get(1).getValue() : 0;
        if (best.getValue() < 3) {
            return new ClassificationDecision(ContractType.OTHER, new BigDecimal("0.35000"),
                    "RULE", VERSION, "未发现足够明确的合同类型特征", List.of());
        }
        BigDecimal confidence = BigDecimal.valueOf(best.getValue())
                .divide(BigDecimal.valueOf(best.getValue() + second + 2L), 5, RoundingMode.HALF_UP)
                .min(new BigDecimal("0.99000"));
        List<ClassificationDecision.Evidence> evidence = matches.stream()
                .filter(item -> item.source().equals(best.getKey().name())).toList();
        return new ClassificationDecision(best.getKey(), confidence, "RULE", VERSION,
                "规则命中 " + evidence.size() + " 个特征", evidence);
    }

    private String excerpt(String text, String keyword) {
        int index = text.indexOf(keyword);
        int start = Math.max(0, index - 40);
        int end = Math.min(text.length(), index + keyword.length() + 80);
        return text.substring(start, end).replaceAll("\\s+", " ");
    }
}
