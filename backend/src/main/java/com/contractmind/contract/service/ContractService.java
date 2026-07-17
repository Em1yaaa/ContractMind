package com.contractmind.contract.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.contractmind.contract.entity.ContractDocumentEntity;
import com.contractmind.contract.entity.ContractEntity;
import com.contractmind.contract.exception.ContractNotFoundException;
import com.contractmind.contract.exception.DuplicateContractFileException;
import com.contractmind.contract.mapper.ContractDocumentMapper;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.contract.vo.*;
import com.contractmind.security.AuthenticatedUser;
import com.contractmind.storage.MinioProperties;
import com.contractmind.storage.MinioService;
import com.contractmind.validation.FileValidationService;
import com.contractmind.validation.ValidatedFile;
import java.io.ByteArrayInputStream;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

@Service
public class ContractService {
    private static final Logger log = LoggerFactory.getLogger(ContractService.class);
    private final ContractMapper contractMapper;
    private final ContractDocumentMapper documentMapper;
    private final FileValidationService validationService;
    private final MinioService minioService;
    private final MinioProperties minioProperties;

    public ContractService(ContractMapper contractMapper, ContractDocumentMapper documentMapper,
            FileValidationService validationService, MinioService minioService, MinioProperties minioProperties) {
        this.contractMapper = contractMapper; this.documentMapper = documentMapper;
        this.validationService = validationService; this.minioService = minioService; this.minioProperties = minioProperties;
    }

    @Transactional
    public ContractView upload(AuthenticatedUser user, MultipartFile file, String requestedName) {
        ValidatedFile valid = validationService.validate(file);
        if (documentMapper.countByOwnerAndSha256(user.id(), valid.sha256()) > 0) throw new DuplicateContractFileException();
        String objectKey = LocalDate.now().format(DateTimeFormatter.ofPattern("yyyy/MM/dd")) + "/" + UUID.randomUUID() + "." + valid.extension();
        minioService.upload(objectKey, new ByteArrayInputStream(valid.content()), valid.size(), valid.contentType());
        try {
            LocalDateTime now = LocalDateTime.now();
            ContractEntity contract = new ContractEntity();
            contract.setOwnerUserId(user.id()); contract.setContractName(resolveName(requestedName, valid.originalFilename()));
            contract.setStatus("UPLOADED"); contract.setCreatedAt(now); contract.setUpdatedAt(now);
            contractMapper.insert(contract);
            ContractDocumentEntity document = new ContractDocumentEntity();
            document.setContractId(contract.getId()); document.setOriginalFilename(valid.originalFilename());
            document.setObjectKey(objectKey); document.setBucketName(minioService.bucketName());
            document.setFileExtension(valid.extension()); document.setContentType(valid.contentType());
            document.setFileSize(valid.size()); document.setSha256(valid.sha256()); document.setCreatedAt(now);
            documentMapper.insert(document);
            return toView(contract, document);
        } catch (RuntimeException databaseFailure) {
            try { minioService.delete(objectKey); }
            catch (RuntimeException cleanupFailure) { databaseFailure.addSuppressed(cleanupFailure); log.error("Failed to compensate object {}", objectKey); }
            throw databaseFailure;
        }
    }

    public ContractPageView list(AuthenticatedUser user, long page, long size) {
        long safePage = Math.max(1, page), safeSize = Math.min(100, Math.max(1, size));
        LambdaQueryWrapper<ContractEntity> query = new LambdaQueryWrapper<ContractEntity>()
                .eq(!isAdmin(user), ContractEntity::getOwnerUserId, user.id()).orderByDesc(ContractEntity::getCreatedAt);
        Page<ContractEntity> result = contractMapper.selectPage(Page.of(safePage, safeSize), query);
        var records = result.getRecords().stream().map(c -> toView(c, findDocument(c.getId()))).toList();
        return new ContractPageView(records, result.getTotal(), safePage, safeSize);
    }

    public ContractView get(AuthenticatedUser user, Long id) {
        ContractEntity contract = accessible(user, id);
        return toView(contract, findDocument(id));
    }

    public DownloadUrlView downloadUrl(AuthenticatedUser user, Long id) {
        accessible(user, id);
        ContractDocumentEntity document = findDocument(id);
        return new DownloadUrlView(minioService.createDownloadUrl(document.getObjectKey()), minioProperties.presignedExpirySeconds());
    }

    @Transactional
    public void delete(AuthenticatedUser user, Long id) {
        ContractEntity contract = accessible(user, id);
        ContractDocumentEntity document = findDocument(id);
        byte[] backup = minioService.download(document.getObjectKey());
        minioService.delete(document.getObjectKey());
        try {
            documentMapper.deleteById(document.getId());
            contractMapper.deleteById(contract.getId());
        } catch (RuntimeException databaseFailure) {
            try { minioService.restore(document.getObjectKey(), backup, document.getContentType()); }
            catch (RuntimeException restoreFailure) { databaseFailure.addSuppressed(restoreFailure); log.error("Failed to restore object {}", document.getObjectKey()); }
            throw databaseFailure;
        }
    }

    private ContractEntity accessible(AuthenticatedUser user, Long id) {
        ContractEntity c = contractMapper.selectById(id);
        if (c == null || (!isAdmin(user) && !user.id().equals(c.getOwnerUserId()))) throw new ContractNotFoundException();
        return c;
    }

    private ContractDocumentEntity findDocument(Long contractId) {
        ContractDocumentEntity d = documentMapper.selectOne(new LambdaQueryWrapper<ContractDocumentEntity>()
                .eq(ContractDocumentEntity::getContractId, contractId));
        if (d == null) throw new ContractNotFoundException();
        return d;
    }

    private boolean isAdmin(AuthenticatedUser user) { return "ADMIN".equals(user.roleCode()); }
    private String resolveName(String requested, String filename) {
        String value = requested == null || requested.isBlank() ? filename.substring(0, filename.lastIndexOf('.')) : requested.trim();
        if (value.length() > 255) value = value.substring(0, 255);
        return value;
    }
    private ContractView toView(ContractEntity c, ContractDocumentEntity d) {
        return new ContractView(c.getId(), c.getOwnerUserId(), c.getContractName(), c.getContractType(), c.getStatus(),
                c.getRiskLevel(), c.getCreatedAt(), c.getUpdatedAt(), new DocumentView(d.getOriginalFilename(), d.getContentType(),
                d.getFileSize(), d.getFileExtension(), d.getSha256()));
    }
}
