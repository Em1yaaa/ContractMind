package com.contractmind.contract.vo;

public record DocumentView(String originalFilename, String contentType, long fileSize, String fileExtension, String sha256) {
}
