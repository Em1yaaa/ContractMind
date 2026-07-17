package com.contractmind.auth;

import com.contractmind.security.AuthenticatedUser;

public record UserView(Long id, String username, String displayName, String roleCode) {
    public static UserView from(AuthenticatedUser user) {
        return new UserView(user.id(), user.username(), user.displayName(), user.roleCode());
    }
}

