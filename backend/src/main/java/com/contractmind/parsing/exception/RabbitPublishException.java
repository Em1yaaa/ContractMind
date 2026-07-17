package com.contractmind.parsing.exception;

public class RabbitPublishException extends RuntimeException {
    public RabbitPublishException(String message, Throwable cause) { super(message, cause); }
    public RabbitPublishException(String message) { super(message); }
}
