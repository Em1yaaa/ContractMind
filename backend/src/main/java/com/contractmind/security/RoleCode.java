package com.contractmind.security;

import java.util.Locale;

public enum RoleCode {
    ADMIN,
    LAW_USER,
    USER;

    public static RoleCode fromDatabase(String value) {
        if (value == null || value.isBlank()) {
            return USER;
        }
        try {
            return valueOf(value.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException ignored) {
            return USER;
        }
    }
}

