package com.contractmind.parsing.controller;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.contractmind.config.SecurityConfig;
import com.contractmind.parsing.service.AdminParseTaskService;
import com.contractmind.security.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(AdminParseTaskController.class)
@Import({SecurityConfig.class, JwtAuthenticationFilter.class, RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class})
class AdminParseTaskSecurityTest {
    @Autowired MockMvc mvc;
    @MockitoBean AdminParseTaskService service;
    @MockitoBean JwtService jwt;
    @MockitoBean DatabaseUserDetailsService users;

    @Test void normalUserCannotListTasks() throws Exception {
        mvc.perform(get("/api/admin/parse-tasks").with(user(new AuthenticatedUser(2L, "u", "x", "U", "USER", true))))
                .andExpect(status().isForbidden());
    }
}
