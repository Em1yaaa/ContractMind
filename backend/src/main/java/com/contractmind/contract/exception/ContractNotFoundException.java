package com.contractmind.contract.exception;

public class ContractNotFoundException extends RuntimeException {
    public ContractNotFoundException() { super("Contract not found"); }
}
