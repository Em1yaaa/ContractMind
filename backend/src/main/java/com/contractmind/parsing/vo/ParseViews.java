package com.contractmind.parsing.vo;
import java.time.Instant; import java.time.LocalDateTime; import java.util.List;
public final class ParseViews { private ParseViews(){}
 public record Task(Long id,String status,String parserType,int attemptCount,int maxAttempts,String messageId,String workerId,LocalDateTime startedAt,LocalDateTime heartbeatAt,LocalDateTime nextRetryAt,LocalDateTime finishedAt,String errorCode,String errorMessage){}
 public record Start(Long taskId,Long contractId,String status,String messageId,Instant acceptedAt){}
 public record Status(Long contractId,String contractStatus,Task task){}
 public record Content(Long contractId,String rawText,String cleanText,int characterCount,int paragraphCount,String languageCode){}
 public record Chunk(int chunkIndex,String chunkText,int characterCount,Integer startOffset,Integer endOffset){}
 public record ChunkPage(List<Chunk> records,long total,long page,long size){}
}
