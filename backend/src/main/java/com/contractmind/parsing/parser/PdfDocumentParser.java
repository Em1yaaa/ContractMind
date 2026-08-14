package com.contractmind.parsing.parser;
import com.contractmind.parsing.exception.DocumentParseException; import com.contractmind.parsing.model.ParseErrorCode;
import com.contractmind.parsing.ocr.OcrClient; import com.contractmind.parsing.ocr.OcrResult;
import java.io.*; import java.util.*; import javax.imageio.ImageIO; import org.apache.pdfbox.Loader; import org.apache.pdfbox.io.RandomAccessReadBuffer; import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.rendering.PDFRenderer; import org.apache.pdfbox.rendering.ImageType; import org.apache.pdfbox.text.PDFTextStripper; import org.springframework.beans.factory.annotation.Autowired; import org.springframework.stereotype.Component;
@Component public class PdfDocumentParser implements DocumentParser {
 private static final int MAX_PAGES=500, MIN_TEXT=20, MAX_TEXT=5_000_000;
 private final OcrClient ocr;
 public PdfDocumentParser(){this.ocr=null;}
 @Autowired public PdfDocumentParser(OcrClient ocr){this.ocr=ocr;}
 public ParsedDocument parse(InputStream input) {
  try (RandomAccessReadBuffer source=new RandomAccessReadBuffer(input); PDDocument doc=Loader.loadPDF(source)) {
   if(doc.isEncrypted()) throw new DocumentParseException(ParseErrorCode.ENCRYPTED_PDF,"Encrypted PDF is not supported");
   if(doc.getNumberOfPages()>MAX_PAGES) throw new DocumentParseException(ParseErrorCode.PARSE_INTERNAL_ERROR,"PDF exceeds 500 page limit");
   PDFTextStripper stripper=new PDFTextStripper(); stripper.setPageStart(""); stripper.setPageEnd(""); List<ParsedDocument.Paragraph> paragraphs=new ArrayList<>(); StringBuilder all=new StringBuilder();
   for(int page=1;page<=doc.getNumberOfPages();page++){stripper.setStartPage(page);stripper.setEndPage(page);String pageText=stripper.getText(doc).strip();if(!pageText.isBlank()){for(String value:pageText.split("\\R+")){String clean=value.strip();if(!clean.isBlank())paragraphs.add(new ParsedDocument.Paragraph(paragraphs.size(),page,clean,null));}all.append(pageText).append("\n\n");}}
   String text=all.toString();
   if(text.length()>MAX_TEXT) throw new DocumentParseException(ParseErrorCode.PARSE_INTERNAL_ERROR,"Extracted text is too large");
   if(text.strip().length()<MIN_TEXT){if(ocr==null)throw new DocumentParseException(ParseErrorCode.SCANNED_PDF_OCR_REQUIRED,"PDF may be scanned and OCR is unavailable");paragraphs.clear();all.setLength(0);PDFRenderer renderer=new PDFRenderer(doc);for(int page=0;page<doc.getNumberOfPages();page++){ByteArrayOutputStream image=new ByteArrayOutputStream();ImageIO.write(renderer.renderImageWithDPI(page,180,ImageType.RGB),"png",image);OcrResult result=ocr.recognize(image.toByteArray(),"page-"+(page+1)+".png","image/png");for(OcrResult.OcrLine line:result.lines()){if(line.text()!=null&&!line.text().isBlank()){String box=com.fasterxml.jackson.databind.json.JsonMapper.builder().build().writeValueAsString(line.box());paragraphs.add(new ParsedDocument.Paragraph(paragraphs.size(),page+1,line.text().strip(),box));all.append(line.text().strip()).append('\n');}}all.append('\n');}text=all.toString();}
   if(text.length()>MAX_TEXT) throw new DocumentParseException(ParseErrorCode.PARSE_INTERNAL_ERROR,"Extracted text is too large");
   return new ParsedDocument(text,null,paragraphs);
  } catch(DocumentParseException e){throw e;} catch(org.apache.pdfbox.pdmodel.encryption.InvalidPasswordException e){throw new DocumentParseException(ParseErrorCode.ENCRYPTED_PDF,"Encrypted PDF is not supported",e);}
  catch(IOException e){throw new DocumentParseException(ParseErrorCode.CORRUPTED_DOCUMENT,"PDF is damaged or unreadable",e);}
 }
}
