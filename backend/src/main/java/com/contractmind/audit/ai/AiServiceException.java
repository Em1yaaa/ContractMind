package com.contractmind.audit.ai;
public class AiServiceException extends RuntimeException {private final String code;private final boolean retryable;public AiServiceException(String code,String message,boolean retryable,Throwable cause){super(message,cause);this.code=code;this.retryable=retryable;}public String code(){return code;}public boolean retryable(){return retryable;}}
