package com.skincare.service;

import com.skincare.config.JwtTokenProvider;
import com.skincare.dto.AuthRequest;
import com.skincare.dto.AuthResponse;
import com.skincare.dto.RegisterRequest;
import com.skincare.dto.UserResponse;
import com.skincare.exception.AppException;
import com.skincare.model.Role;
import com.skincare.model.User;
import com.skincare.repository.UserRepository;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuthService {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtTokenProvider jwtTokenProvider;

    public AuthService(UserRepository userRepository,
                       PasswordEncoder passwordEncoder,
                       JwtTokenProvider jwtTokenProvider) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtTokenProvider = jwtTokenProvider;
    }

    @Transactional
    public AuthResponse register(RegisterRequest request) {
        // 1. Check if email already registered
        if (userRepository.existsByEmail(request.getEmail())) {
            throw new AppException("Email is already registered. Please login.", HttpStatus.CONFLICT);
        }

        // 2. Hash password and build new User
        String encodedPassword = passwordEncoder.encode(request.getPassword());
        User newUser = new User(
                request.getEmail().trim().toLowerCase(),
                encodedPassword,
                request.getFullName().trim(),
                Role.ROLE_USER
        );

        // 3. Save to database
        User savedUser = userRepository.save(newUser);

        // 4. Generate JWT token
        String token = jwtTokenProvider.generateToken(savedUser.getEmail());

        // 5. Return AuthResponse
        UserResponse userResponse = UserResponse.fromUser(savedUser);
        return new AuthResponse(token, userResponse);
    }

    public AuthResponse login(AuthRequest request) {
        String email = request.getEmail().trim().toLowerCase();

        // 1. Find user by email
        User user = userRepository.findByEmail(email)
                .orElseThrow(() -> new AppException("Invalid email or password.", HttpStatus.UNAUTHORIZED));

        // 2. Check password matches hash
        boolean passwordMatches = passwordEncoder.matches(request.getPassword(), user.getPasswordHash());
        if (!passwordMatches) {
            throw new AppException("Invalid email or password.", HttpStatus.UNAUTHORIZED);
        }

        // 3. Check if account is active
        if (!user.isActive()) {
            throw new AppException("Your account has been deactivated. Please contact support.", HttpStatus.FORBIDDEN);
        }

        // 4. Generate JWT token
        String token = jwtTokenProvider.generateToken(user.getEmail());

        // 5. Return response
        UserResponse userResponse = UserResponse.fromUser(user);
        return new AuthResponse(token, userResponse);
    }

    public UserResponse getCurrentUser(String email) {
        User user = userRepository.findByEmail(email)
                .orElseThrow(() -> new AppException("User not found.", HttpStatus.NOT_FOUND));

        return UserResponse.fromUser(user);
    }
}
