package com.contractmind.validation;

public record ValidatedFile(
        byte[] content, String originalFilename, String extension,
        String contentType, long size, String sha256) {
}
