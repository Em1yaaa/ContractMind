package com.contractmind.parsing.text; public record TextChunk(int index,String text,int startOffset,int endOffset){public int characterCount(){return text.length();}}
