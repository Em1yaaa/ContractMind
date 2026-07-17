package com.contractmind.contract;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import com.contractmind.contract.entity.*;
import com.contractmind.contract.exception.ContractNotFoundException;
import com.contractmind.contract.mapper.*;
import com.contractmind.contract.service.ContractService;
import com.contractmind.security.AuthenticatedUser;
import com.contractmind.storage.*;
import com.contractmind.validation.*;
import java.io.InputStream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;

class ContractServiceTest {
    ContractMapper contracts = mock(ContractMapper.class); ContractDocumentMapper documents = mock(ContractDocumentMapper.class);
    FileValidationService validation = mock(FileValidationService.class); MinioService minio = mock(MinioService.class);
    ContractService service;
    AuthenticatedUser user = new AuthenticatedUser(2L, "user", "x", "User", "USER", true);
    @BeforeEach void setup() { service = new ContractService(contracts, documents, validation, minio,
            new MinioProperties("http://localhost:9000", "access", "12345678", "contract-files", 600)); }

    @Test void successfulPdfUploadPersistsMetadata() {
        valid(); when(minio.bucketName()).thenReturn("contract-files"); when(contracts.insert(any(ContractEntity.class))).thenAnswer(i -> { ((ContractEntity)i.getArgument(0)).setId(9L); return 1; });
        var result = service.upload(user, file(), null);
        assertThat(result.id()).isEqualTo(9L); verify(minio).upload(anyString(), any(InputStream.class), eq(8L), eq("application/pdf")); verify(documents).insert(any(ContractDocumentEntity.class));
    }
    @Test void minioFailureLeavesDatabaseUntouched() {
        valid(); doThrow(new StorageException("down", new RuntimeException())).when(minio).upload(anyString(), any(), anyLong(), anyString());
        assertThatThrownBy(() -> service.upload(user, file(), null)).isInstanceOf(StorageException.class);
        verifyNoInteractions(contracts);
    }
    @Test void databaseFailureDeletesUploadedObject() {
        valid(); doThrow(new RuntimeException("db")).when(contracts).insert(any(ContractEntity.class));
        assertThatThrownBy(() -> service.upload(user, file(), null)).isInstanceOf(RuntimeException.class);
        verify(minio).delete(anyString());
    }
    @Test void anotherUsersContractIsHidden() {
        ContractEntity c = contract(3L); when(contracts.selectById(1L)).thenReturn(c);
        assertThatThrownBy(() -> service.get(user, 1L)).isInstanceOf(ContractNotFoundException.class);
    }
    @Test void adminCanAccessAnotherUsersContractAndUrl() {
        ContractEntity c = contract(3L); ContractDocumentEntity d = document();
        when(contracts.selectById(1L)).thenReturn(c); when(documents.selectOne(any())).thenReturn(d); when(minio.createDownloadUrl("key")).thenReturn("http://signed");
        var admin = new AuthenticatedUser(1L, "admin", "x", "Admin", "ADMIN", true);
        assertThat(service.downloadUrl(admin, 1L).url()).isEqualTo("http://signed");
    }
    private void valid() { when(validation.validate(any())).thenReturn(new ValidatedFile("%PDF-x\n".getBytes(), "a.pdf", "pdf", "application/pdf", 8, "sha")); }
    private MockMultipartFile file() { return new MockMultipartFile("file", "a.pdf", "application/pdf", "%PDF-x\n".getBytes()); }
    private ContractEntity contract(long owner) { ContractEntity c = new ContractEntity(); c.setId(1L); c.setOwnerUserId(owner); c.setContractName("A"); c.setStatus("UPLOADED"); return c; }
    private ContractDocumentEntity document() { ContractDocumentEntity d = new ContractDocumentEntity(); d.setId(2L); d.setContractId(1L); d.setObjectKey("key"); d.setFileSize(8L); d.setOriginalFilename("a.pdf"); d.setContentType("application/pdf"); d.setFileExtension("pdf"); d.setSha256("sha"); return d; }
}
