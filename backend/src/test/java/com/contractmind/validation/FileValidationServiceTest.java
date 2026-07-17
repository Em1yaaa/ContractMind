package com.contractmind.validation;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import com.contractmind.contract.exception.InvalidFileException;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.web.multipart.MultipartFile;
import static org.mockito.Mockito.*;

class FileValidationServiceTest {
    private final FileValidationService service = new FileValidationService();

    @Test void acceptsRealPdf() {
        var file = new MockMultipartFile("file", "agreement.pdf", "application/pdf", "%PDF-1.7\nbody".getBytes());
        assertThat(service.validate(file).extension()).isEqualTo("pdf");
    }
    @Test void rejectsIllegalExtension() {
        var file = new MockMultipartFile("file", "malware.exe", "application/octet-stream", new byte[]{1});
        assertThatThrownBy(() -> service.validate(file)).isInstanceOf(InvalidFileException.class);
    }
    @Test void rejectsEmptyFile() {
        var file = new MockMultipartFile("file", "empty.pdf", "application/pdf", new byte[0]);
        assertThatThrownBy(() -> service.validate(file)).isInstanceOf(InvalidFileException.class);
    }
    @Test void rejectsPathTraversal() {
        var file = new MockMultipartFile("file", "../secret.pdf", "application/pdf", "%PDF-".getBytes());
        assertThatThrownBy(() -> service.validate(file)).isInstanceOf(InvalidFileException.class);
    }
    @Test void rejectsSpoofedPdf() {
        var file = new MockMultipartFile("file", "fake.pdf", "application/pdf", "not pdf".getBytes());
        assertThatThrownBy(() -> service.validate(file)).isInstanceOf(InvalidFileException.class);
    }
    @Test void rejectsFileLargerThanFiftyMegabytes() throws Exception {
        MultipartFile file = mock(MultipartFile.class);
        when(file.isEmpty()).thenReturn(false);
        when(file.getSize()).thenReturn(FileValidationService.MAX_SIZE + 1);
        assertThatThrownBy(() -> service.validate(file)).isInstanceOf(InvalidFileException.class)
                .hasMessageContaining("50 MB");
        verify(file, never()).getBytes();
    }
}
