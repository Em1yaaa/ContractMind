package com.contractmind.contract;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import com.contractmind.config.SecurityConfig;
import com.contractmind.contract.controller.ContractController;
import com.contractmind.contract.service.ContractService;
import com.contractmind.security.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(ContractController.class)
@Import({SecurityConfig.class, JwtAuthenticationFilter.class, RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class})
class ContractSecurityTest {
    @Autowired MockMvc mockMvc;
    @MockitoBean ContractService contractService;
    @MockitoBean JwtService jwtService;
    @MockitoBean DatabaseUserDetailsService userDetailsService;
    @Test void anonymousUploadReturns401() throws Exception {
        mockMvc.perform(multipart("/api/contracts").file("file", "%PDF-".getBytes())).andExpect(status().isUnauthorized()).andExpect(jsonPath("$.code").value("AUTH_UNAUTHORIZED"));
    }
}
