package com.contractmind.classification.controller;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.contractmind.classification.service.AdminClassificationTaskService;
import com.contractmind.config.SecurityConfig;
import com.contractmind.security.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(AdminClassificationTaskController.class)
@Import({SecurityConfig.class, JwtAuthenticationFilter.class, RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class})
class AdminClassificationTaskSecurityTest {
    @Autowired MockMvc mvc;
    @MockitoBean AdminClassificationTaskService service;
    @MockitoBean JwtService jwt;
    @MockitoBean DatabaseUserDetailsService users;

    @Test void normalUserReceivesForbidden() throws Exception {
        mvc.perform(get("/api/admin/classification-tasks")
                        .with(user(new AuthenticatedUser(2L, "u", "x", "U", "USER", true))))
                .andExpect(status().isForbidden());
    }

    @Test void adminMayAccessTaskList() throws Exception {
        mvc.perform(get("/api/admin/classification-tasks")
                        .with(user(new AuthenticatedUser(1L, "admin", "x", "Admin", "ADMIN", true))))
                .andExpect(status().isOk());
    }
}
