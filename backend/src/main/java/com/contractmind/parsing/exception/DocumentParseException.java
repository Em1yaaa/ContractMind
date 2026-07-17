package com.contractmind.parsing.exception;
import com.contractmind.parsing.model.ParseErrorCode;
public class DocumentParseException extends RuntimeException {
    private final ParseErrorCode code;
    public DocumentParseException(ParseErrorCode code, String message) { super(message); this.code = code; }
    public DocumentParseException(ParseErrorCode code, String message, Throwable cause) { super(message, cause); this.code = code; }
    public ParseErrorCode getCode() { return code; }
}
