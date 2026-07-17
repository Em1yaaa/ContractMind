package com.contractmind.bootstrap;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.contractmind.user.SysUser;
import com.contractmind.user.SysUserMapper;
import com.contractmind.security.RoleCode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

@Component
public class AdminUserInitializer implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(AdminUserInitializer.class);

    private final SysUserMapper userMapper;
    private final PasswordEncoder passwordEncoder;
    private final String username;
    private final String password;
    private final String displayName;

    public AdminUserInitializer(
            SysUserMapper userMapper,
            PasswordEncoder passwordEncoder,
            @Value("${contractmind.bootstrap.admin-username}") String username,
            @Value("${contractmind.bootstrap.admin-password}") String password,
            @Value("${contractmind.bootstrap.admin-display-name}") String displayName) {
        this.userMapper = userMapper;
        this.passwordEncoder = passwordEncoder;
        this.username = username;
        this.password = password;
        this.displayName = displayName;
    }

    @Override
    public void run(ApplicationArguments args) {
        SysUser existingUser = userMapper.selectOne(Wrappers.<SysUser>lambdaQuery()
                .eq(SysUser::getUsername, username));
        if (existingUser != null) {
            if (RoleCode.ADMIN.name().equals(existingUser.getRoleCode())) {
                log.info("初始管理员 {} 已存在且角色正确，跳过创建", username);
                return;
            }
            SysUser roleUpdate = new SysUser();
            roleUpdate.setId(existingUser.getId());
            roleUpdate.setRoleCode(RoleCode.ADMIN.name());
            userMapper.updateById(roleUpdate);
            log.info("已将现有管理员账号 {} 的角色安全更新为 ADMIN", username);
            return;
        }
        if (!StringUtils.hasText(password)) {
            log.info("INITIAL_ADMIN_PASSWORD 未设置，跳过初始管理员创建");
            return;
        }
        if (password.length() < 12 || password.startsWith("replace_with_")) {
            throw new IllegalStateException(
                    "INITIAL_ADMIN_PASSWORD 必须修改为至少 12 位的非示例密码");
        }
        SysUser user = new SysUser();
        user.setUsername(username);
        user.setPasswordHash(passwordEncoder.encode(password));
        user.setDisplayName(displayName);
        user.setRoleCode(RoleCode.ADMIN.name());
        user.setStatus(1);
        userMapper.insert(user);
        log.info("初始管理员 {} 创建完成，请在首次登录后更换密码", username);
    }
}
