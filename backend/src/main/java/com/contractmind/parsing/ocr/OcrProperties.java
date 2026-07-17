package com.contractmind.parsing.ocr;
import jakarta.validation.constraints.*; import org.springframework.boot.context.properties.ConfigurationProperties; import org.springframework.validation.annotation.Validated;
@Validated @ConfigurationProperties(prefix="contractmind.ocr") public record OcrProperties(@NotBlank String baseUrl,@Min(1) int connectTimeoutSeconds,@Min(1) int readTimeoutSeconds){}
