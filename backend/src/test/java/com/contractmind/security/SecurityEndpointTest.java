package com.contractmind.security;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.contractmind.admin.AdminController;
import com.contractmind.auth.AuthController;
import com.contractmind.auth.AuthService;
import com.contractmind.auth.LoginResponse;
import com.contractmind.auth.UserView;
import com.contractmind.config.SecurityConfig;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = {AdminController.class, AuthController.class})
@Import({
        SecurityConfig.class,
        JwtAuthenticationFilter.class,
        RestAuthenticationEntryPoint.class,
        RestAccessDeniedHandler.class
})
class SecurityEndpointTest {

    @Autowired
    private MockMvc mockMvc;

    @MockitoBean
    private AuthService authService;

    @MockitoBean
    private JwtService jwtService;

    @MockitoBean
    private DatabaseUserDetailsService userDetailsService;

    @Test
    void adminShouldAccessAdminPing() throws Exception {
        mockMvc.perform(get("/api/admin/ping").with(user(admin())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.message").value("admin access granted"));
    }

    @Test
    void normalUserShouldReceiveForbiddenForAdminPing() throws Exception {
        mockMvc.perform(get("/api/admin/ping").with(user(normalUser())))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.code").value("AUTH_FORBIDDEN"));
    }

    @Test
    void anonymousShouldReceiveUnauthorizedForAdminPing() throws Exception {
        mockMvc.perform(get("/api/admin/ping"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("AUTH_UNAUTHORIZED"));
    }

    @Test
    void anonymousShouldReceiveUnauthorizedForCurrentUser() throws Exception {
        mockMvc.perform(get("/api/auth/me"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("AUTH_UNAUTHORIZED"));
    }

    @Test
    void loginResponseShouldContainRoleCode() throws Exception {
        when(authService.login(any())).thenReturn(new LoginResponse(
                "token", "Bearer", 7200, UserView.from(admin())));

        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"admin\",\"password\":\"password\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.user.roleCode").value("ADMIN"));
    }

    @Test
    void currentUserResponseShouldContainRoleCode() throws Exception {
        mockMvc.perform(get("/api/auth/me").with(user(admin())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(1))
                .andExpect(jsonPath("$.username").value("admin"))
                .andExpect(jsonPath("$.displayName").value("系统管理员"))
                .andExpect(jsonPath("$.roleCode").value("ADMIN"));
    }

    private AuthenticatedUser admin() {
        return new AuthenticatedUser(
                1L, "admin", "encoded", "系统管理员", "ADMIN", true);
    }

    private AuthenticatedUser normalUser() {
        return new AuthenticatedUser(
                2L, "user", "encoded", "普通用户", "USER", true);
    }
}
