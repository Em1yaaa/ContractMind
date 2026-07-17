package com.contractmind.validation;

import com.contractmind.contract.exception.InvalidFileException;
import java.io.ByteArrayInputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

@Service
public class FileValidationService {
    public static final long MAX_SIZE = 50L * 1024 * 1024;
    private static final Map<String, String> TYPES = Map.of(
            "pdf", "application/pdf", "docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "jpg", "image/jpeg", "jpeg", "image/jpeg", "png", "image/png");

    public ValidatedFile validate(MultipartFile file) {
        if (file == null || file.isEmpty() || file.getSize() == 0) throw new InvalidFileException("File must not be empty");
        if (file.getSize() > MAX_SIZE) throw new InvalidFileException("File must not exceed 50 MB");
        String name = file.getOriginalFilename();
        if (name == null || name.isBlank() || name.contains("/") || name.contains("\\") || name.indexOf('\0') >= 0)
            throw new InvalidFileException("Invalid filename");
        int dot = name.lastIndexOf('.');
        String ext = dot < 1 ? "" : name.substring(dot + 1).toLowerCase(Locale.ROOT);
        String expectedType = TYPES.get(ext);
        if (expectedType == null) throw new InvalidFileException("Only PDF, DOCX, JPG, JPEG and PNG files are allowed");
        String suppliedType = file.getContentType();
        Set<String> accepted = ext.equals("docx") ? Set.of(expectedType, "application/zip") : Set.of(expectedType);
        if (suppliedType == null || !accepted.contains(suppliedType.toLowerCase(Locale.ROOT)))
            throw new InvalidFileException("File Content-Type does not match its extension");
        try {
            byte[] bytes = file.getBytes();
            if (!matches(ext, bytes)) throw new InvalidFileException("File signature does not match its extension");
            String sha = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
            return new ValidatedFile(bytes, name, ext, expectedType, bytes.length, sha);
        } catch (InvalidFileException exception) {
            throw exception;
        } catch (Exception exception) {
            throw new InvalidFileException("Unable to validate file", exception);
        }
    }

    private boolean matches(String ext, byte[] bytes) throws Exception {
        return switch (ext) {
            case "pdf" -> starts(bytes, new int[]{0x25, 0x50, 0x44, 0x46, 0x2D});
            case "jpg", "jpeg" -> starts(bytes, new int[]{0xFF, 0xD8, 0xFF});
            case "png" -> starts(bytes, new int[]{0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A});
            case "docx" -> isDocx(bytes);
            default -> false;
        };
    }

    private boolean starts(byte[] bytes, int[] signature) {
        if (bytes.length < signature.length) return false;
        for (int i = 0; i < signature.length; i++) if ((bytes[i] & 0xFF) != signature[i]) return false;
        return true;
    }

    private boolean isDocx(byte[] bytes) throws Exception {
        boolean types = false, document = false;
        try (ZipInputStream zip = new ZipInputStream(new ByteArrayInputStream(bytes))) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if ("[Content_Types].xml".equals(entry.getName())) types = true;
                if ("word/document.xml".equals(entry.getName())) document = true;
            }
        }
        return types && document;
    }
}
