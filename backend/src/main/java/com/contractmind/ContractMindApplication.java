package com.contractmind;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class ContractMindApplication {

    public static void main(String[] args) {
        SpringApplication.run(ContractMindApplication.class, args);
    }
}
