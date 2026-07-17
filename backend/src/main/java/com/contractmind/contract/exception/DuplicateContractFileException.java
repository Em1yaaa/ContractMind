package com.contractmind.contract.exception;

public class DuplicateContractFileException extends RuntimeException {
    public DuplicateContractFileException() { super("The same file has already been uploaded"); }
}
