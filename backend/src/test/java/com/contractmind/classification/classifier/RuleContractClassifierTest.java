package com.contractmind.classification.classifier;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.contractmind.classification.model.ContractType;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class RuleContractClassifierTest {
    private final RuleContractClassifier classifier = new RuleContractClassifier();

    @ParameterizedTest
    @MethodSource("examples")
    void classifiesEverySupportedMachineType(ContractType expected, String title, String text) {
        var result = classifier.classify(title, text);
        assertThat(result.type()).isEqualTo(expected);
        assertThat(result.classifierVersion()).isEqualTo("rule-v1");
        assertThat(result.evidence()).isNotEmpty();
    }

    static Stream<Arguments> examples() {
        return Stream.of(
                Arguments.of(ContractType.SALES, "\u4e70\u5356\u5408\u540c", "\u5356\u65b9\u5411\u4e70\u65b9\u4ea4\u4ed8\u8d27\u7269\u548c\u4ef7\u6b3e"),
                Arguments.of(ContractType.SERVICE, "\u670d\u52a1\u5408\u540c", "\u670d\u52a1\u5185\u5bb9\u3001\u670d\u52a1\u8d39\u548c\u9a8c\u6536"),
                Arguments.of(ContractType.LEASE, "\u79df\u8d41\u5408\u540c", "\u51fa\u79df\u65b9\u6309\u79df\u8d41\u671f\u9650\u6536\u53d6\u79df\u91d1"),
                Arguments.of(ContractType.EMPLOYMENT, "\u52b3\u52a8\u5408\u540c", "\u7528\u4eba\u5355\u4f4d\u5411\u52b3\u52a8\u8005\u652f\u4ed8\u5de5\u8d44"),
                Arguments.of(ContractType.LOAN, "\u501f\u6b3e\u5408\u540c", "\u501f\u6b3e\u4eba\u6309\u5229\u7387\u5411\u8d37\u6b3e\u4eba\u8fd8\u6b3e"),
                Arguments.of(ContractType.CONSTRUCTION, "\u5efa\u8bbe\u5de5\u7a0b\u5408\u540c", "\u53d1\u5305\u4eba\u4e0e\u627f\u5305\u4eba\u7ea6\u5b9a\u5de5\u7a0b\u6b3e\u548c\u7ae3\u5de5"),
                Arguments.of(ContractType.NDA, "\u4fdd\u5bc6\u534f\u8bae", "\u4fdd\u5bc6\u4fe1\u606f\u3001\u5546\u4e1a\u79d8\u5bc6\u548c\u4fdd\u5bc6\u4e49\u52a1"),
                Arguments.of(ContractType.LICENSE, "\u8bb8\u53ef\u5408\u540c", "\u8bb8\u53ef\u65b9\u7ea6\u5b9a\u77e5\u8bc6\u4ea7\u6743\u6388\u6743\u8303\u56f4"),
                Arguments.of(ContractType.AGENCY, "\u4ee3\u7406\u5408\u540c", "\u59d4\u6258\u4eba\u6388\u4e88\u4ee3\u7406\u4eba\u4ee3\u7406\u6743\u9650\u5e76\u652f\u4ed8\u4f63\u91d1"));
    }

    @Test void fallsBackToOtherWithoutClearEvidence() {
        assertThat(classifier.classify("\u5408\u540c", "\u53cc\u65b9\u9075\u5b88\u7ea6\u5b9a").type()).isEqualTo(ContractType.OTHER);
    }

    @Test void contractTypeWhitelistRejectsUnknownCode() {
        assertThatThrownBy(() -> ContractType.require("ROOT")).isInstanceOf(IllegalArgumentException.class);
    }
}
