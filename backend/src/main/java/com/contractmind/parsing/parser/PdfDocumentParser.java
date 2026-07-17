package com.contractmind.parsing.parser;
import com.contractmind.parsing.exception.DocumentParseException; import com.contractmind.parsing.model.ParseErrorCode;
import java.io.*; import org.apache.pdfbox.Loader; import org.apache.pdfbox.io.RandomAccessReadBuffer; import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.text.PDFTextStripper; import org.springframework.stereotype.Component;
@Component public class PdfDocumentParser implements DocumentParser {
 private static final int MAX_PAGES=500, MIN_TEXT=20, MAX_TEXT=5_000_000;
 public ParsedDocument parse(InputStream input) {
  try (RandomAccessReadBuffer source=new RandomAccessReadBuffer(input); PDDocument doc=Loader.loadPDF(source)) {
   if(doc.isEncrypted()) throw new DocumentParseException(ParseErrorCode.ENCRYPTED_PDF,"Encrypted PDF is not supported");
   if(doc.getNumberOfPages()>MAX_PAGES) throw new DocumentParseException(ParseErrorCode.PARSE_INTERNAL_ERROR,"PDF exceeds 500 page limit");
   PDFTextStripper stripper=new PDFTextStripper(); stripper.setPageStart(""); stripper.setPageEnd("\n\n"); String text=stripper.getText(doc);
   if(text.length()>MAX_TEXT) throw new DocumentParseException(ParseErrorCode.PARSE_INTERNAL_ERROR,"Extracted text is too large");
   if(text.strip().length()<MIN_TEXT) throw new DocumentParseException(ParseErrorCode.SCANNED_PDF_OCR_REQUIRED,"PDF contains too little extractable text and may be scanned");
   return new ParsedDocument(text,null);
  } catch(DocumentParseException e){throw e;} catch(org.apache.pdfbox.pdmodel.encryption.InvalidPasswordException e){throw new DocumentParseException(ParseErrorCode.ENCRYPTED_PDF,"Encrypted PDF is not supported",e);}
  catch(IOException e){throw new DocumentParseException(ParseErrorCode.CORRUPTED_DOCUMENT,"PDF is damaged or unreadable",e);}
 }
}
