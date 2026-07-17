package com.contractmind.parsing.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.contractmind.contract.entity.ContractDocumentEntity;
import com.contractmind.contract.entity.ContractEntity;
import com.contractmind.contract.exception.ContractNotFoundException;
import com.contractmind.contract.mapper.ContractDocumentMapper;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.parsing.entity.ContractParsedContentEntity;
import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.entity.ContractTextChunkEntity;
import com.contractmind.parsing.exception.DocumentParseException;
import com.contractmind.parsing.exception.ParsedContentNotFoundException;
import com.contractmind.parsing.mapper.ContractParsedContentMapper;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import com.contractmind.parsing.mapper.ContractTextChunkMapper;
import com.contractmind.parsing.messaging.AsyncParsingProperties;
import com.contractmind.parsing.model.ParseErrorCode;
import com.contractmind.parsing.model.ParserType;
import com.contractmind.parsing.ocr.OcrClient;
import com.contractmind.parsing.ocr.OcrResult;
import com.contractmind.parsing.parser.DocxDocumentParser;
import com.contractmind.parsing.parser.ParsedDocument;
import com.contractmind.parsing.parser.PdfDocumentParser;
import com.contractmind.parsing.text.TextChunkingService;
import com.contractmind.parsing.text.TextCleaningService;
import com.contractmind.parsing.vo.ParseViews;
import com.contractmind.security.AuthenticatedUser;
import com.contractmind.storage.MinioService;
import java.io.IOException;
import java.io.InputStream;
import org.springframework.stereotype.Service;

@Service
public class ContractParsingService {
    private final ContractMapper contracts;
    private final ContractDocumentMapper documents;
    private final ContractParseTaskMapper tasks;
    private final ContractParsedContentMapper contents;
    private final ContractTextChunkMapper chunks;
    private final MinioService minio;
    private final PdfDocumentParser pdf;
    private final DocxDocumentParser docx;
    private final OcrClient ocr;
    private final TextCleaningService cleaning;
    private final TextChunkingService chunking;
    private final ParsePersistenceService persistence;
    private final AsyncParsingProperties properties;

    public ContractParsingService(ContractMapper contracts, ContractDocumentMapper documents,
            ContractParseTaskMapper tasks, ContractParsedContentMapper contents,
            ContractTextChunkMapper chunks, MinioService minio, PdfDocumentParser pdf,
            DocxDocumentParser docx, OcrClient ocr, TextCleaningService cleaning,
            TextChunkingService chunking, ParsePersistenceService persistence,
            AsyncParsingProperties properties) {
        this.contracts = contracts; this.documents = documents; this.tasks = tasks;
        this.contents = contents; this.chunks = chunks; this.minio = minio; this.pdf = pdf;
        this.docx = docx; this.ocr = ocr; this.cleaning = cleaning; this.chunking = chunking;
        this.persistence = persistence; this.properties = properties;
    }

    public void executeTask(Long taskId) {
        ContractParseTaskEntity task = tasks.selectById(taskId);
        if (task == null) throw new DocumentParseException(ParseErrorCode.PARSE_INTERNAL_ERROR, "Parse task does not exist");
        ContractEntity contract = contracts.selectById(task.getContractId());
        ContractDocumentEntity document = documents.selectById(task.getDocumentId());
        if (contract == null || document == null || !task.getContractId().equals(document.getContractId())) {
            throw new DocumentParseException(ParseErrorCode.FILE_NOT_FOUND, "Parse task references missing data");
        }
        ParserType type = ParserType.valueOf(task.getParserType());
        tasks.heartbeat(taskId);
        ParsedDocument parsed = parseDocument(taskId, type, document);
        tasks.heartbeat(taskId);
        String clean = cleaning.clean(parsed.text());
        if (clean.isBlank()) throw new DocumentParseException(ParseErrorCode.PARSE_INTERNAL_ERROR, "No usable text was extracted");
        tasks.heartbeat(taskId);
        var parts = chunking.chunk(clean);
        tasks.heartbeat(taskId);
        persistence.success(contract, task, parsed, clean, parts, cleaning.paragraphCount(clean));
    }

    private ParsedDocument parseDocument(Long taskId, ParserType type, ContractDocumentEntity document) {
        if (type == ParserType.PADDLE_OCR) {
            byte[] bytes = minio.download(document.getObjectKey());
            tasks.heartbeat(taskId);
            OcrResult result = ocr.recognize(bytes, document.getOriginalFilename(), document.getContentType());
            return new ParsedDocument(result.text(), result.language());
        }
        try (InputStream stream = minio.openStream(document.getObjectKey())) {
            tasks.heartbeat(taskId);
            return type == ParserType.PDFBOX ? pdf.parse(stream) : docx.parse(stream);
        } catch (IOException exception) {
            throw new DocumentParseException(ParseErrorCode.FILE_NOT_FOUND, "Stored contract file could not be closed", exception);
        }
    }

    public ParseViews.Status status(AuthenticatedUser user, Long id) {
        ContractEntity contract = accessible(user, id);
        return new ParseViews.Status(id, contract.getStatus(), taskView(latest(id)));
    }

    public ParseViews.Content content(AuthenticatedUser user, Long id) {
        accessible(user, id);
        ContractParsedContentEntity content = contents.selectOne(new LambdaQueryWrapper<ContractParsedContentEntity>()
                .eq(ContractParsedContentEntity::getContractId, id));
        if (content == null) throw new ParsedContentNotFoundException();
        return new ParseViews.Content(id, content.getRawText(), content.getCleanText(), content.getCharacterCount(),
                content.getParagraphCount(), content.getLanguageCode());
    }

    public ParseViews.ChunkPage chunks(AuthenticatedUser user, Long id, long page, long size) {
        accessible(user, id);
        ContractParsedContentEntity content = contents.selectOne(new LambdaQueryWrapper<ContractParsedContentEntity>()
                .eq(ContractParsedContentEntity::getContractId, id));
        if (content == null) throw new ParsedContentNotFoundException();
        long current = Math.max(1, page), pageSize = Math.min(100, Math.max(1, size));
        var result = chunks.selectPage(Page.of(current, pageSize), new LambdaQueryWrapper<ContractTextChunkEntity>()
                .eq(ContractTextChunkEntity::getParsedContentId, content.getId())
                .orderByAsc(ContractTextChunkEntity::getChunkIndex));
        return new ParseViews.ChunkPage(result.getRecords().stream()
                .map(value -> new ParseViews.Chunk(value.getChunkIndex(), value.getChunkText(), value.getCharacterCount(), value.getStartOffset(), value.getEndOffset()))
                .toList(), result.getTotal(), current, pageSize);
    }

    private ContractEntity accessible(AuthenticatedUser user, Long id) {
        ContractEntity contract = contracts.selectById(id);
        if (contract == null || (!"ADMIN".equals(user.roleCode()) && !user.id().equals(contract.getOwnerUserId()))) throw new ContractNotFoundException();
        return contract;
    }

    private ContractParseTaskEntity latest(Long contractId) {
        return tasks.selectOne(new LambdaQueryWrapper<ContractParseTaskEntity>()
                .eq(ContractParseTaskEntity::getContractId, contractId).orderByDesc(ContractParseTaskEntity::getId).last("LIMIT 1"));
    }

    private ParseViews.Task taskView(ContractParseTaskEntity task) {
        if (task == null) return null;
        return new ParseViews.Task(task.getId(), task.getStatus(), task.getParserType(),
                task.getAttemptCount() == null ? 0 : task.getAttemptCount(), properties.maxAttempts(),
                task.getMessageId(), task.getWorkerId(), task.getStartedAt(), task.getHeartbeatAt(),
                task.getNextRetryAt(), task.getFinishedAt(), task.getErrorCode(), task.getErrorMessage());
    }
}
