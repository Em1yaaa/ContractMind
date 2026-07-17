package com.contractmind.auth;

import com.contractmind.security.AuthenticatedUser;
import com.contractmind.security.JwtService;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

@Service
public class AuthService {

    private final AuthenticationManager authenticationManager;
    private final JwtService jwtService;

    public AuthService(AuthenticationManager authenticationManager, JwtService jwtService) {
        this.authenticationManager = authenticationManager;
        this.jwtService = jwtService;
    }

    public LoginResponse login(LoginRequest request) {
        Authentication authentication = authenticationManager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        request.username().trim(), request.password()));
        AuthenticatedUser user = (AuthenticatedUser) authentication.getPrincipal();
        return new LoginResponse(
                jwtService.createToken(user),
                "Bearer",
                jwtService.expirationSeconds(),
                UserView.from(user));
    }
}

