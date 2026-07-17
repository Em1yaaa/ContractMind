package com.contractmind.parsing.entity;
import com.baomidou.mybatisplus.annotation.*; import java.time.LocalDateTime;
@TableName("contract_text_chunk") public class ContractTextChunkEntity {
 @TableId(type=IdType.AUTO) private Long id; private Long contractId; private Long parsedContentId; private Integer chunkIndex; private String chunkText;
 private Integer characterCount; private Integer startOffset; private Integer endOffset; private LocalDateTime createdAt;
 public Long getId(){return id;} public void setId(Long v){id=v;} public Long getContractId(){return contractId;} public void setContractId(Long v){contractId=v;}
 public Long getParsedContentId(){return parsedContentId;} public void setParsedContentId(Long v){parsedContentId=v;} public Integer getChunkIndex(){return chunkIndex;} public void setChunkIndex(Integer v){chunkIndex=v;}
 public String getChunkText(){return chunkText;} public void setChunkText(String v){chunkText=v;} public Integer getCharacterCount(){return characterCount;} public void setCharacterCount(Integer v){characterCount=v;}
 public Integer getStartOffset(){return startOffset;} public void setStartOffset(Integer v){startOffset=v;} public Integer getEndOffset(){return endOffset;} public void setEndOffset(Integer v){endOffset=v;}
 public LocalDateTime getCreatedAt(){return createdAt;} public void setCreatedAt(LocalDateTime v){createdAt=v;}
}
