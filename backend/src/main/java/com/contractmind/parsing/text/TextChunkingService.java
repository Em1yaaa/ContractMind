package com.contractmind.parsing.text;
import java.util.*; import org.springframework.stereotype.Service;
@Service public class TextChunkingService {
 static final int TARGET=1200, MAX=2000, OVERLAP=150;
 public List<TextChunk> chunk(String text){ List<TextChunk> out=new ArrayList<>(); if(text==null||text.isBlank())return out; int start=0,index=0;
  while(start<text.length()){ int desired=Math.min(text.length(),start+TARGET), end=text.length()<=start+MAX?text.length():boundary(text,start,desired,Math.min(text.length(),start+MAX));
   if(end<=start)end=Math.min(text.length(),start+MAX); String value=text.substring(start,end).strip(); if(!value.isEmpty())out.add(new TextChunk(index++,value,start,end));
   if(end==text.length())break; int next=Math.max(start+1,end-OVERLAP); start=next;
  } return out; }
 private int boundary(String text,int start,int desired,int max){ for(int i=desired;i<max;i++)if(isBoundary(text.charAt(i)))return i+1; for(int i=desired;i>start+400;i--)if(isBoundary(text.charAt(i-1)))return i; return max; }
 private boolean isBoundary(char c){return c=='\n'||c=='。'||c=='！'||c=='？'||c==';'||c=='；';}
}
