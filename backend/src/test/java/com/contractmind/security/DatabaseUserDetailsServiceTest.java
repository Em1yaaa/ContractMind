package com.contractmind.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.contractmind.user.SysUser;
import com.contractmind.user.SysUserMapper;
import org.junit.jupiter.api.Test;

class DatabaseUserDetailsServiceTest {

    private final SysUserMapper userMapper = mock(SysUserMapper.class);
    private final DatabaseUserDetailsService userDetailsService =
            new DatabaseUserDetailsService(userMapper);

    @Test
    void shouldGenerateRoleAdminFromDatabase() {
        assertRole("ADMIN", "ROLE_ADMIN");
    }

    @Test
    void shouldGenerateRoleLawUserFromDatabase() {
        assertRole("LAW_USER", "ROLE_LAW_USER");
    }

    @Test
    void shouldGenerateRoleUserFromDatabase() {
        assertRole("USER", "ROLE_USER");
    }

    @Test
    void shouldDisableUserWhenStatusIsNotOne() {
        SysUser user = user("USER");
        user.setStatus(0);
        when(userMapper.selectOne(any())).thenReturn(user);

        AuthenticatedUser details =
                (AuthenticatedUser) userDetailsService.loadUserByUsername("tester");

        assertThat(details.isEnabled()).isFalse();
    }

    @Test
    void shouldFallbackIllegalRoleToUser() {
        assertRole("UNTRUSTED_ROLE", "ROLE_USER");
    }

    private void assertRole(String roleCode, String authority) {
        when(userMapper.selectOne(any())).thenReturn(user(roleCode));

        AuthenticatedUser details =
                (AuthenticatedUser) userDetailsService.loadUserByUsername("tester");

        assertThat(details.roleCode()).isEqualTo(authority.substring(5));
        assertThat(details.getAuthorities())
                .extracting("authority")
                .containsExactly(authority);
    }

    private SysUser user(String roleCode) {
        SysUser user = new SysUser();
        user.setId(9L);
        user.setUsername("tester");
        user.setPasswordHash("encoded");
        user.setDisplayName("测试用户");
        user.setRoleCode(roleCode);
        user.setStatus(1);
        return user;
    }
}

