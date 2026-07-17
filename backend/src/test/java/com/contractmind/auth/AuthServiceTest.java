package com.contractmind.auth;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.contractmind.security.AuthenticatedUser;
import com.contractmind.security.JwtService;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

class AuthServiceTest {

    @Test
    void shouldReturnTokenAndUserAfterSuccessfulAuthentication() {
        AuthenticationManager authenticationManager = mock(AuthenticationManager.class);
        JwtService jwtService = mock(JwtService.class);
        AuthenticatedUser user =
                new AuthenticatedUser(1L, "admin", "encoded", "系统管理员", "ADMIN", true);
        when(authenticationManager.authenticate(any()))
                .thenReturn(UsernamePasswordAuthenticationToken.authenticated(
                        user, null, user.getAuthorities()));
        when(jwtService.createToken(user)).thenReturn("signed-token");
        when(jwtService.expirationSeconds()).thenReturn(7200L);

        LoginResponse response = new AuthService(authenticationManager, jwtService)
                .login(new LoginRequest("admin", "password"));

        assertThat(response.accessToken()).isEqualTo("signed-token");
        assertThat(response.tokenType()).isEqualTo("Bearer");
        assertThat(response.expiresIn()).isEqualTo(7200L);
        assertThat(response.user().username()).isEqualTo("admin");
        assertThat(response.user().roleCode()).isEqualTo("ADMIN");
    }
}

