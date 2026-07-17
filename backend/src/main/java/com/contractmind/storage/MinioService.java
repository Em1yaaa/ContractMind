package com.contractmind.storage;

import io.minio.BucketExistsArgs;
import io.minio.DeleteBucketPolicyArgs;
import io.minio.errors.ErrorResponseException;
import io.minio.MakeBucketArgs;
import io.minio.MinioClient;
import io.minio.GetObjectArgs;
import io.minio.GetPresignedObjectUrlArgs;
import io.minio.PutObjectArgs;
import io.minio.RemoveObjectArgs;
import io.minio.Http.Method;
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class MinioService {
    private static final Logger log = LoggerFactory.getLogger(MinioService.class);

    private final MinioClient minioClient;
    private final MinioProperties properties;

    public MinioService(MinioClient minioClient, MinioProperties properties) {
        this.minioClient = minioClient;
        this.properties = properties;
    }

    public void ensurePrivateBucket() {
        try {
            boolean exists = minioClient.bucketExists(
                    BucketExistsArgs.builder().bucket(properties.bucket()).build());
            if (!exists) {
                minioClient.makeBucket(
                        MakeBucketArgs.builder().bucket(properties.bucket()).build());
                log.info("MinIO bucket {} created", properties.bucket());
            }
            try {
                minioClient.deleteBucketPolicy(
                        DeleteBucketPolicyArgs.builder().bucket(properties.bucket()).build());
            } catch (ErrorResponseException exception) {
                if (!"NoSuchBucketPolicy".equals(exception.errorResponse().code())) throw exception;
            }
            log.info("MinIO bucket {} is ready with no public bucket policy", properties.bucket());
        } catch (Exception exception) {
            throw new StorageException("MinIO bucket 初始化失败", exception);
        }
    }

    public String bucketName() {
        return properties.bucket();
    }

    public void upload(String objectKey, InputStream stream, long size, String contentType) {
        try {
            minioClient.putObject(PutObjectArgs.builder().bucket(properties.bucket()).object(objectKey)
                    .stream(stream, size, -1L).contentType(contentType).build());
        } catch (Exception exception) {
            throw new StorageException("MinIO file upload failed", exception);
        }
    }

    public byte[] download(String objectKey) {
        try (InputStream stream = minioClient.getObject(
                GetObjectArgs.builder().bucket(properties.bucket()).object(objectKey).build())) {
            return stream.readAllBytes();
        } catch (Exception exception) {
            throw new StorageException("MinIO file download failed", exception);
        }
    }

    public InputStream openStream(String objectKey) {
        try {
            return minioClient.getObject(
                    GetObjectArgs.builder().bucket(properties.bucket()).object(objectKey).build());
        } catch (Exception exception) {
            throw new StorageException("MinIO file stream could not be opened", exception);
        }
    }

    public void delete(String objectKey) {
        try {
            minioClient.removeObject(
                    RemoveObjectArgs.builder().bucket(properties.bucket()).object(objectKey).build());
        } catch (Exception exception) {
            throw new StorageException("MinIO file deletion failed", exception);
        }
    }

    public void restore(String objectKey, byte[] content, String contentType) {
        upload(objectKey, new ByteArrayInputStream(content), content.length, contentType);
    }

    public String createDownloadUrl(String objectKey) {
        try {
            return minioClient.getPresignedObjectUrl(GetPresignedObjectUrlArgs.builder()
                    .method(Method.GET).bucket(properties.bucket()).object(objectKey)
                    .expiry(properties.presignedExpirySeconds(), TimeUnit.SECONDS).build());
        } catch (Exception exception) {
            throw new StorageException("MinIO presigned URL generation failed", exception);
        }
    }
}
