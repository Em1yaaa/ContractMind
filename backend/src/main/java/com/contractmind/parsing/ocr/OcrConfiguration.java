package com.contractmind.parsing.ocr;
import java.time.Duration; import org.springframework.boot.context.properties.EnableConfigurationProperties; import org.springframework.context.annotation.*; import org.springframework.http.client.SimpleClientHttpRequestFactory; import org.springframework.web.client.RestClient;
@Configuration @EnableConfigurationProperties(OcrProperties.class) public class OcrConfiguration {
 @Bean RestClient ocrRestClient(OcrProperties p){var f=new SimpleClientHttpRequestFactory();f.setConnectTimeout(Duration.ofSeconds(p.connectTimeoutSeconds()));f.setReadTimeout(Duration.ofSeconds(p.readTimeoutSeconds()));return RestClient.builder().baseUrl(p.baseUrl()).requestFactory(f).build();}
}
