package com.contractmind.contract.controller;

import com.contractmind.contract.service.ContractService;
import com.contractmind.contract.vo.ContractPageView;
import com.contractmind.contract.vo.ContractView;
import com.contractmind.contract.vo.DownloadUrlView;
import com.contractmind.security.AuthenticatedUser;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/contracts")
@SecurityRequirement(name = "bearerAuth")
public class ContractController {
    private final ContractService contractService;
    public ContractController(ContractService contractService) { this.contractService = contractService; }

    @PostMapping(consumes = "multipart/form-data")
    @ResponseStatus(HttpStatus.CREATED)
    @Operation(summary = "Upload a contract", description = "PDF/DOCX/JPG/JPEG/PNG, maximum 50 MB")
    public ContractView upload(@AuthenticationPrincipal AuthenticatedUser user,
            @RequestPart("file") MultipartFile file,
            @RequestParam(value = "contractName", required = false) String contractName) {
        return contractService.upload(user, file, contractName);
    }

    @GetMapping
    public ContractPageView list(@AuthenticationPrincipal AuthenticatedUser user,
            @RequestParam(defaultValue = "1") long page, @RequestParam(defaultValue = "10") long size) {
        return contractService.list(user, page, size);
    }

    @GetMapping("/{id}")
    public ContractView get(@AuthenticationPrincipal AuthenticatedUser user, @PathVariable Long id) {
        return contractService.get(user, id);
    }

    @GetMapping("/{id}/download-url")
    public DownloadUrlView downloadUrl(@AuthenticationPrincipal AuthenticatedUser user, @PathVariable Long id) {
        return contractService.downloadUrl(user, id);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@AuthenticationPrincipal AuthenticatedUser user, @PathVariable Long id) {
        contractService.delete(user, id);
    }
}
