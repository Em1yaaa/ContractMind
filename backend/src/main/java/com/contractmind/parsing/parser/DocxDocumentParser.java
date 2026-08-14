package com.contractmind.parsing.parser;
import com.contractmind.parsing.exception.DocumentParseException; import com.contractmind.parsing.model.ParseErrorCode;
import java.io.*; import java.util.*; import org.apache.poi.openxml4j.util.ZipSecureFile; import org.apache.poi.xwpf.usermodel.*; import org.springframework.stereotype.Component;
@Component public class DocxDocumentParser implements DocumentParser {
 public ParsedDocument parse(InputStream input) {
  ZipSecureFile.setMinInflateRatio(0.01); ZipSecureFile.setMaxEntrySize(50L*1024*1024); ZipSecureFile.setMaxTextSize(10L*1024*1024);
  try(XWPFDocument doc=new XWPFDocument(input)) { List<String> parts=new ArrayList<>();
   for(IBodyElement element:doc.getBodyElements()) {
    if(element instanceof XWPFParagraph p && !p.getText().isBlank()) parts.add(p.getText());
    else if(element instanceof XWPFTable t) for(XWPFTableRow row:t.getRows()) { String line=row.getTableCells().stream().map(XWPFTableCell::getText).map(String::strip).filter(s->!s.isEmpty()).reduce((a,b)->a+"\t"+b).orElse(""); if(!line.isBlank()) parts.add(line); }
   }
   String text=String.join("\n",parts); if(text.isBlank()) throw new DocumentParseException(ParseErrorCode.CORRUPTED_DOCUMENT,"DOCX contains no readable text");
   List<ParsedDocument.Paragraph> paragraphs=new ArrayList<>(); for(String part:parts) paragraphs.add(new ParsedDocument.Paragraph(paragraphs.size(),null,part,null));
   return new ParsedDocument(text,null,paragraphs);
  } catch(DocumentParseException e){throw e;} catch(Exception e){throw new DocumentParseException(ParseErrorCode.CORRUPTED_DOCUMENT,"DOCX is damaged or unreadable",e);}
 }
}
