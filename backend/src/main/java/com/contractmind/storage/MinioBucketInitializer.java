package com.contractmind.storage;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class MinioBucketInitializer implements ApplicationRunner {
    private final MinioService minioService;

    public MinioBucketInitializer(MinioService minioService) {
        this.minioService = minioService;
    }

    @Override
    public void run(ApplicationArguments args) {
        minioService.ensurePrivateBucket();
    }
}
