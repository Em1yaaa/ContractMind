package com.contractmind.parsing.ocr; import java.util.List;
public record OcrResult(String text,List<OcrLine> lines,double averageConfidence,String language,Integer detectedRotation){ public record OcrLine(String text,double confidence,List<List<Double>> box){} }
