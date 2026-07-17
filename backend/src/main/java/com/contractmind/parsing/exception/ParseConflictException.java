package com.contractmind.parsing.exception;
public class ParseConflictException extends RuntimeException { public ParseConflictException() { super("Contract parsing is already in progress"); } }
