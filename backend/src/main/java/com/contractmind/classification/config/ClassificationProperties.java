package com.contractmind.classification.config;
import java.math.BigDecimal; import org.springframework.boot.context.properties.ConfigurationProperties;
@ConfigurationProperties("contractmind.classification") public record ClassificationProperties(int maxAttempts,long retryDelayMilliseconds,long stuckTimeoutSeconds,long recoveryScanMilliseconds,boolean recoveryEnabled,boolean qwenEnabled,BigDecimal qwenThreshold,boolean qwenFallbackOther,String aiServiceBaseUrl){}
