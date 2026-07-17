package com.contractmind.parsing.service;

import com.contractmind.parsing.exception.DocumentParseException;
import com.contractmind.parsing.model.ParseErrorCode;
import com.contractmind.storage.StorageException;
import java.util.EnumSet;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;

@Component
public class ParseFailureClassifier {
    private static final EnumSet<ParseErrorCode> NON_RETRYABLE = EnumSet.of(
            ParseErrorCode.UNSUPPORTED_FORMAT,
            ParseErrorCode.ENCRYPTED_PDF,
            ParseErrorCode.SCANNED_PDF_OCR_REQUIRED,
            ParseErrorCode.CORRUPTED_DOCUMENT,
            ParseErrorCode.OCR_EMPTY_RESULT,
            ParseErrorCode.FILE_NOT_FOUND);

    public Failure classify(Throwable failure) {
        if (failure instanceof DocumentParseException documentFailure) {
            boolean retryable = !NON_RETRYABLE.contains(documentFailure.getCode());
            return new Failure(documentFailure.getCode().name(), safe(documentFailure.getMessage()), retryable);
        }
        if (failure instanceof StorageException || failure instanceof TransientDataAccessException) {
            return new Failure("TEMPORARY_INFRASTRUCTURE_ERROR", "A temporary infrastructure error interrupted parsing", true);
        }
        return new Failure(ParseErrorCode.PARSE_INTERNAL_ERROR.name(), "Document parsing failed", true);
    }

    private String safe(String message) {
        if (message == null || message.isBlank()) return "Document parsing failed";
        return message.length() > 1000 ? message.substring(0, 1000) : message;
    }

    public record Failure(String code, String message, boolean retryable) {}
}
