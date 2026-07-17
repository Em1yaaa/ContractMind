package com.contractmind.security;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class JwtServiceTest {

    private final JwtService jwtService =
            new JwtService("0123456789abcdef0123456789abcdef", 30);

    @Test
    void shouldCreateAndValidateToken() {
        AuthenticatedUser user =
                new AuthenticatedUser(1L, "admin", "encoded", "系统管理员", "ADMIN", true);

        String token = jwtService.createToken(user);

        assertThat(jwtService.extractUsername(token)).isEqualTo("admin");
        assertThat(jwtService.extractRoleCode(token)).isEqualTo("ADMIN");
        assertThat(jwtService.isValid(token, user)).isTrue();
        assertThat(jwtService.expirationSeconds()).isEqualTo(1800);
    }
}
