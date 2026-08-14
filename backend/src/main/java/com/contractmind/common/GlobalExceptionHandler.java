package com.contractmind.common;

import java.util.stream.Collectors;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.AuthenticationException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import com.contractmind.contract.exception.ContractNotFoundException;
import com.contractmind.contract.exception.DuplicateContractFileException;
import com.contractmind.contract.exception.InvalidFileException;
import com.contractmind.storage.StorageException;
import com.contractmind.parsing.exception.*;
import com.contractmind.classification.exception.ClassificationConflictException;
import com.contractmind.messaging.MessagingPublishException;
import com.contractmind.audit.service.AuditTaskService.AuditConflictException;
import com.contractmind.audit.service.AuditResultService.AuditResultNotFoundException;

@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler(AuthenticationException.class)
    @ResponseStatus(HttpStatus.UNAUTHORIZED)
    ApiError handleAuthentication() {
        return ApiError.of("AUTH_BAD_CREDENTIALS", "用户名或密码错误");
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    ApiError handleValidation(MethodArgumentNotValidException exception) {
        String message = exception.getBindingResult().getFieldErrors().stream()
                .map(error -> error.getDefaultMessage())
                .collect(Collectors.joining("；"));
        return ApiError.of("REQUEST_INVALID", message);
    }

    @ExceptionHandler(InvalidFileException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    ApiError handleInvalidFile(InvalidFileException exception) {
        return ApiError.of("FILE_INVALID", exception.getMessage());
    }

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    @ResponseStatus(HttpStatus.PAYLOAD_TOO_LARGE)
    ApiError handleTooLarge() { return ApiError.of("FILE_TOO_LARGE", "File must not exceed 50 MB"); }

    @ExceptionHandler(ContractNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    ApiError handleNotFound() { return ApiError.of("CONTRACT_NOT_FOUND", "Contract not found"); }

    @ExceptionHandler(DuplicateContractFileException.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    ApiError handleDuplicate(DuplicateContractFileException exception) {
        return ApiError.of("CONTRACT_FILE_DUPLICATE", exception.getMessage());
    }

    @ExceptionHandler(StorageException.class)
    @ResponseStatus(HttpStatus.BAD_GATEWAY)
    ApiError handleStorage() { return ApiError.of("STORAGE_UNAVAILABLE", "File storage is temporarily unavailable"); }

    @ExceptionHandler(ParseConflictException.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    ApiError handleParseConflict(ParseConflictException exception) { return ApiError.of("PARSE_ALREADY_RUNNING", exception.getMessage()); }

    @ExceptionHandler(ParsedContentNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    ApiError handleParsedContentMissing(ParsedContentNotFoundException exception) { return ApiError.of("PARSED_CONTENT_NOT_FOUND", exception.getMessage()); }

    @ExceptionHandler(DocumentParseException.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_ENTITY)
    ApiError handleDocumentParse(DocumentParseException exception) { return ApiError.of(exception.getCode().name(), exception.getMessage()); }

    @ExceptionHandler(RabbitPublishException.class)
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    ApiError handleRabbitPublish() { return ApiError.of("PARSE_QUEUE_UNAVAILABLE", "Parsing queue is temporarily unavailable; the pending task will be recovered automatically"); }

    @ExceptionHandler(MessagingPublishException.class)
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    ApiError handleMessagingPublish() { return ApiError.of("QUEUE_UNAVAILABLE", "Task queue is temporarily unavailable; the pending task will be recovered automatically"); }

    @ExceptionHandler(ClassificationConflictException.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    ApiError handleClassificationConflict(ClassificationConflictException exception) { return ApiError.of("CLASSIFICATION_CONFLICT", exception.getMessage()); }

    @ExceptionHandler(AuditConflictException.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    ApiError handleAuditConflict(AuditConflictException exception) { return ApiError.of("AUDIT_ALREADY_RUNNING", exception.getMessage()); }

    @ExceptionHandler(AuditResultNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    ApiError handleAuditResultMissing(AuditResultNotFoundException exception) { return ApiError.of("AUDIT_RESULT_NOT_FOUND", exception.getMessage()); }

    @ExceptionHandler(IllegalArgumentException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    ApiError handleIllegalArgument(IllegalArgumentException exception) { return ApiError.of("REQUEST_INVALID", exception.getMessage()); }
}
