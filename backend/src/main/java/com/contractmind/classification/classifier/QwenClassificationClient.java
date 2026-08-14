package com.contractmind.classification.classifier;

import com.contractmind.classification.config.ClassificationProperties;
import com.contractmind.classification.exception.ClassificationException;
import com.contractmind.classification.model.ClassificationDecision;
import com.contractmind.classification.model.ContractType;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class QwenClassificationClient {
    private final RestClient client;

    public QwenClassificationClient(ClassificationProperties properties, RestClient.Builder builder,
            @Value("${contractmind.classification.qwen-timeout-seconds:20}") long timeoutSeconds) {
        var requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(Duration.ofSeconds(Math.min(5, timeoutSeconds)));
        requestFactory.setReadTimeout(Duration.ofSeconds(timeoutSeconds));
        client = builder.baseUrl(properties.aiServiceBaseUrl()).requestFactory(requestFactory).build();
    }

    public ClassificationDecision classify(Long contractId, String title, String text) {
        try {
            Response response = client.post().uri("/classify-contract")
                    .body(new Request(contractId, title, limitText(text), ContractType.codes()))
                    .retrieve().body(Response.class);
            if (response == null) {
                throw new ClassificationException("QWEN_EMPTY_RESPONSE",
                        "Qwen classification returned no result", true);
            }
            ContractType type = ContractType.require(response.typeCode());
            if (response.confidence() == null || response.confidence().compareTo(BigDecimal.ZERO) < 0
                    || response.confidence().compareTo(BigDecimal.ONE) > 0) {
                throw new ClassificationException("QWEN_INVALID_RESPONSE",
                        "Qwen confidence is invalid", true);
            }
            List<ClassificationDecision.Evidence> evidence = response.evidence() == null ? List.of()
                    : response.evidence().stream().map(item -> new ClassificationDecision.Evidence(
                            item.keyword(), item.excerpt(), 1, type.name())).toList();
            return new ClassificationDecision(type, response.confidence(), "QWEN", "qwen-v1",
                    response.reasoningSummary(), evidence);
        } catch (ClassificationException exception) {
            throw exception;
        } catch (IllegalArgumentException exception) {
            throw new ClassificationException("QWEN_INVALID_RESPONSE",
                    "Qwen returned an unknown contract type", true, exception);
        } catch (Exception exception) {
            throw new ClassificationException("QWEN_UNAVAILABLE",
                    "Qwen classification is temporarily unavailable", true, exception);
        }
    }

    private String limitText(String text) {
        if (text == null) return "";
        return text.substring(0, Math.min(text.length(), 200_000));
    }

    record Request(Long contractId, String title, String cleanedText, List<String> allowedTypes) {}
    record Evidence(String keyword, String excerpt) {}
    record Response(String typeCode, BigDecimal confidence,
            String reasoningSummary, List<Evidence> evidence) {}
}
