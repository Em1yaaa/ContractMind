package com.contractmind.parsing.controller;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.contractmind.config.SecurityConfig;
import com.contractmind.parsing.service.AsyncParseTaskService;
import com.contractmind.parsing.service.ContractParsingService;
import com.contractmind.parsing.vo.ParseViews;
import com.contractmind.security.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(ContractParsingController.class)
@Import({SecurityConfig.class, JwtAuthenticationFilter.class, RestAuthenticationEntryPoint.class, RestAccessDeniedHandler.class})
class AsyncParseControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean ContractParsingService parsing;
    @MockitoBean AsyncParseTaskService async;
    @MockitoBean JwtService jwt;
    @MockitoBean DatabaseUserDetailsService users;

    @Test void parseReturns202AndPending() throws Exception {
        when(async.submit(any(), eq(1L))).thenReturn(new ParseViews.Start(10L, 1L, "PENDING", "message-id", Instant.now()));
        var principal = new AuthenticatedUser(2L, "user", "encoded", "User", "USER", true);
        mvc.perform(post("/api/contracts/1/parse").with(user(principal)))
                .andExpect(status().isAccepted()).andExpect(jsonPath("$.status").value("PENDING"))
                .andExpect(jsonPath("$.taskId").value(10));
    }
}
