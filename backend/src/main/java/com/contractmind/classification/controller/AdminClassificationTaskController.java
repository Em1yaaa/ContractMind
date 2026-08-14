package com.contractmind.classification.controller;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.contractmind.classification.service.AdminClassificationTaskService;
import com.contractmind.classification.vo.ClassificationViews;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@org.springframework.context.annotation.Profile("legacy-stage-api")
@RequestMapping("/api/admin")
@SecurityRequirement(name = "bearerAuth")
public class AdminClassificationTaskController {
    private final AdminClassificationTaskService service;

    public AdminClassificationTaskController(AdminClassificationTaskService service) {
        this.service = service;
    }

    @GetMapping("/classification-tasks")
    public Page<ClassificationViews.AdminTask> list(
            @RequestParam(defaultValue = "1") long page,
            @RequestParam(defaultValue = "20") long size,
            @RequestParam(required = false) String status,
            @RequestParam(required = false) Long contractId) {
        return service.list(page, size, status, contractId);
    }

    @GetMapping("/classification-dead-letter-summary")
    public Map<String, Long> deadSummary() { return service.deadSummary(); }

    @PostMapping("/classification-tasks/{taskId}/retry")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public ClassificationViews.Start retry(@PathVariable Long taskId) { return service.retry(taskId); }
}
