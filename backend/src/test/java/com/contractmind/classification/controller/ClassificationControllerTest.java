package com.contractmind.classification.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.contractmind.classification.service.ClassificationTaskService;
import com.contractmind.classification.vo.ClassificationViews;
import com.contractmind.config.SecurityConfig;
import com.contractmind.security.AuthenticatedUser;
import com.contractmind.security.DatabaseUserDetailsService;
import com.contractmind.security.JwtAuthenticationFilter;
import com.contractmind.security.JwtService;
import com.contractmind.security.RestAccessDeniedHandler;
import com.contractmind.security.RestAuthenticationEntryPoint;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(ClassificationController.class)
@Import({SecurityConfig.class, JwtAuthenticationFilter.class,
        RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class})
class ClassificationControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean ClassificationTaskService service;
    @MockitoBean JwtService jwt;
    @MockitoBean DatabaseUserDetailsService users;

    @Test void classifyReturnsAccepted() throws Exception {
        when(service.submit(any(), eq(1L))).thenReturn(new ClassificationViews.Start(
                7L, 1L, "PENDING", "message", Instant.now()));
        var principal = new AuthenticatedUser(2L, "user", "x", "User", "USER", true);
        mvc.perform(post("/api/contracts/1/classify").with(user(principal)))
                .andExpect(status().isAccepted())
                .andExpect(jsonPath("$.taskId").value(7))
                .andExpect(jsonPath("$.status").value("PENDING"));
    }
}
