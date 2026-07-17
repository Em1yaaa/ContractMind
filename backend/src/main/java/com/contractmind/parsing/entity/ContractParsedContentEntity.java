package com.contractmind.parsing.entity;
import com.baomidou.mybatisplus.annotation.*; import java.time.LocalDateTime;
@TableName("contract_parsed_content") public class ContractParsedContentEntity {
 @TableId(type=IdType.AUTO) private Long id; private Long contractId; private Long documentId; private Long parseTaskId; private String rawText; private String cleanText;
 private Integer characterCount; private Integer paragraphCount; private String languageCode; private LocalDateTime createdAt; private LocalDateTime updatedAt;
 public Long getId(){return id;} public void setId(Long v){id=v;} public Long getContractId(){return contractId;} public void setContractId(Long v){contractId=v;}
 public Long getDocumentId(){return documentId;} public void setDocumentId(Long v){documentId=v;} public Long getParseTaskId(){return parseTaskId;} public void setParseTaskId(Long v){parseTaskId=v;}
 public String getRawText(){return rawText;} public void setRawText(String v){rawText=v;} public String getCleanText(){return cleanText;} public void setCleanText(String v){cleanText=v;}
 public Integer getCharacterCount(){return characterCount;} public void setCharacterCount(Integer v){characterCount=v;} public Integer getParagraphCount(){return paragraphCount;} public void setParagraphCount(Integer v){paragraphCount=v;}
 public String getLanguageCode(){return languageCode;} public void setLanguageCode(String v){languageCode=v;} public LocalDateTime getCreatedAt(){return createdAt;} public void setCreatedAt(LocalDateTime v){createdAt=v;}
 public LocalDateTime getUpdatedAt(){return updatedAt;} public void setUpdatedAt(LocalDateTime v){updatedAt=v;}
}
