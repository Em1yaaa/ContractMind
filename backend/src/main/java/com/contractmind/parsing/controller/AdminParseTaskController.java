package com.contractmind.parsing.controller;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.service.AdminParseTaskService;
import com.contractmind.parsing.vo.ParseViews;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import java.time.LocalDateTime;
import java.util.Map;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@org.springframework.context.annotation.Profile("legacy-stage-api")
@RequestMapping("/api/admin")
@SecurityRequirement(name = "bearerAuth")
public class AdminParseTaskController {
    private final AdminParseTaskService service;
    public AdminParseTaskController(AdminParseTaskService service) { this.service = service; }

    @GetMapping("/parse-tasks")
    public Page<ContractParseTaskEntity> list(@RequestParam(defaultValue = "1") long page,
            @RequestParam(defaultValue = "20") long size, @RequestParam(required = false) String status,
            @RequestParam(required = false) Long contractId, @RequestParam(required = false) String parserType,
            @RequestParam(required = false) String messageId,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) LocalDateTime createdFrom,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) LocalDateTime createdTo) {
        return service.list(page, size, status, contractId, parserType, messageId, createdFrom, createdTo);
    }

    @PostMapping("/parse-tasks/{taskId}/retry")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public ParseViews.Start retry(@PathVariable Long taskId) { return service.retry(taskId); }

    @GetMapping("/parse-dead-letter-summary")
    public Map<String, Long> summary() { return service.deadSummary(); }
}
