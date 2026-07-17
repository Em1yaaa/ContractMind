package com.contractmind.auth;

public record LoginResponse(
        String accessToken,
        String tokenType,
        long expiresIn,
        UserView user) {
}

