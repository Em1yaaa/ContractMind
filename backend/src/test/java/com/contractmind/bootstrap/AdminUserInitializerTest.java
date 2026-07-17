package com.contractmind.bootstrap;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.contractmind.user.SysUser;
import com.contractmind.user.SysUserMapper;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.boot.ApplicationArguments;
import org.springframework.security.crypto.password.PasswordEncoder;

class AdminUserInitializerTest {

    @Test
    void shouldOnlyRepairExistingAdminRoleWithoutOverwritingProfileOrPassword() {
        SysUserMapper userMapper = mock(SysUserMapper.class);
        PasswordEncoder passwordEncoder = mock(PasswordEncoder.class);
        SysUser existing = new SysUser();
        existing.setId(1L);
        existing.setUsername("admin");
        existing.setPasswordHash("existing-hash");
        existing.setDisplayName("已修复的中文名称");
        existing.setRoleCode("USER");
        existing.setStatus(1);
        when(userMapper.selectOne(any())).thenReturn(existing);

        AdminUserInitializer initializer = new AdminUserInitializer(
                userMapper, passwordEncoder, "admin", "", "不会覆盖此名称");
        initializer.run(mock(ApplicationArguments.class));

        ArgumentCaptor<SysUser> updateCaptor = ArgumentCaptor.forClass(SysUser.class);
        verify(userMapper).updateById(updateCaptor.capture());
        SysUser update = updateCaptor.getValue();
        assertThat(update.getId()).isEqualTo(1L);
        assertThat(update.getRoleCode()).isEqualTo("ADMIN");
        assertThat(update.getPasswordHash()).isNull();
        assertThat(update.getDisplayName()).isNull();
        verify(passwordEncoder, never()).encode(any());
    }
}

