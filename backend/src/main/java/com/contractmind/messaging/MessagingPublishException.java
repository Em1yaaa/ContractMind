package com.contractmind.messaging;

public class MessagingPublishException extends RuntimeException {
    public MessagingPublishException(String message) { super(message); }
    public MessagingPublishException(String message, Throwable cause) { super(message, cause); }
}
