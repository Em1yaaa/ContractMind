package com.contractmind.parsing.service;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import com.contractmind.contract.entity.ContractDocumentEntity;
import com.contractmind.contract.entity.ContractEntity;
import com.contractmind.contract.mapper.ContractDocumentMapper;
import com.contractmind.contract.mapper.ContractMapper;
import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.mapper.ContractParsedContentMapper;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import com.contractmind.parsing.mapper.ContractTextChunkMapper;
import com.contractmind.parsing.messaging.AsyncParsingProperties;
import com.contractmind.parsing.ocr.OcrClient;
import com.contractmind.parsing.ocr.OcrResult;
import com.contractmind.parsing.parser.DocxDocumentParser;
import com.contractmind.parsing.parser.ParsedDocument;
import com.contractmind.parsing.parser.PdfDocumentParser;
import com.contractmind.parsing.text.TextChunkingService;
import com.contractmind.parsing.text.TextCleaningService;
import com.contractmind.storage.MinioService;
import java.io.ByteArrayInputStream;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ContractParsingServiceTest {
    ContractMapper contracts = mock(ContractMapper.class);
    ContractDocumentMapper documents = mock(ContractDocumentMapper.class);
    ContractParseTaskMapper tasks = mock(ContractParseTaskMapper.class);
    ContractParsedContentMapper contents = mock(ContractParsedContentMapper.class);
    ContractTextChunkMapper chunks = mock(ContractTextChunkMapper.class);
    MinioService minio = mock(MinioService.class);
    PdfDocumentParser pdf = mock(PdfDocumentParser.class);
    DocxDocumentParser docx = mock(DocxDocumentParser.class);
    OcrClient ocr = mock(OcrClient.class);
    ParsePersistenceService persistence = mock(ParsePersistenceService.class);
    ContractParsingService service;

    @BeforeEach
    void setUp() {
        service = new ContractParsingService(contracts, documents, tasks, contents, chunks, minio,
                pdf, docx, ocr, new TextCleaningService(), new TextChunkingService(), persistence,
                new AsyncParsingProperties(3, 30000, 300, 60000, true, 5));
    }

    @Test void workerParsesPdf() {
        arrange("PDFBOX", "pdf");
        when(minio.openStream("key")).thenReturn(new ByteArrayInputStream(new byte[0]));
        when(pdf.parse(any())).thenReturn(new ParsedDocument("PDF contract readable text", "en"));
        service.executeTask(7L);
        verify(persistence).success(any(), any(), any(), eq("PDF contract readable text"), anyList(), eq(1));
    }

    @Test void workerParsesDocx() {
        arrange("POI", "docx");
        when(minio.openStream("key")).thenReturn(new ByteArrayInputStream(new byte[0]));
        when(docx.parse(any())).thenReturn(new ParsedDocument("DOCX contract readable text", "en"));
        service.executeTask(7L);
        verify(persistence).success(any(), any(), any(), eq("DOCX contract readable text"), anyList(), eq(1));
    }

    @Test void workerParsesImageWithOcr() {
        arrange("PADDLE_OCR", "png");
        when(minio.download("key")).thenReturn(new byte[] {1});
        when(ocr.recognize(any(), anyString(), anyString()))
                .thenReturn(new OcrResult("OCR contract readable text", List.of(), .9, "zh", 90));
        service.executeTask(7L);
        verify(persistence).success(any(), any(), any(), eq("OCR contract readable text"), anyList(), eq(1));
    }

    private void arrange(String parserType, String extension) {
        var task = new ContractParseTaskEntity(); task.setId(7L); task.setContractId(1L); task.setDocumentId(2L); task.setParserType(parserType);
        var contract = new ContractEntity(); contract.setId(1L); contract.setStatus("PARSING");
        var document = new ContractDocumentEntity(); document.setId(2L); document.setContractId(1L); document.setObjectKey("key");
        document.setFileExtension(extension); document.setOriginalFilename("a." + extension); document.setContentType("application/octet-stream");
        when(tasks.selectById(7L)).thenReturn(task); when(contracts.selectById(1L)).thenReturn(contract); when(documents.selectById(2L)).thenReturn(document);
    }
}
