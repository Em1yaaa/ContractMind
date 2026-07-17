package com.contractmind.parsing.text;
import org.springframework.stereotype.Service;
@Service public class TextCleaningService {
 public String clean(String text) { if(text==null)return ""; return text.replace("\r\n","\n").replace('\r','\n').replace("\u0000","").replace("\u200B","")
   .replaceAll("[ \\t]+(?=\\n)","").replaceAll("\\n[ \\t]*\\n(?:[ \\t]*\\n)+","\n\n").strip(); }
 public int paragraphCount(String text){ if(text==null||text.isBlank())return 0; return (int)java.util.Arrays.stream(text.split("\\n+")).filter(s->!s.isBlank()).count(); }
}
