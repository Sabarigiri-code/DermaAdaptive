package com.skincare.controller;

import com.skincare.dto.ApiResponse;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.Map;

@RestController
@RequestMapping("/api/health")
@Tag(name = "Health Check", description = "Backend system health endpoint")
public class HealthController {

    @GetMapping
    @Operation(summary = "Check backend service status")
    public ResponseEntity<ApiResponse<Map<String, Object>>> checkHealth() {
        Map<String, Object> status = new HashMap<>();
        status.put("status", "UP");
        status.put("service", "skincare-backend");
        status.put("version", "1.0.0");
        status.put("timestamp", LocalDateTime.now());

        return ResponseEntity.ok(ApiResponse.ok("Backend service is healthy and operational.", status));
    }
}
