package com.contractmind.parsing.parser;

import java.util.List;

public record ParsedDocument(String text, String languageCode, List<Paragraph> paragraphs) {
    public ParsedDocument(String text, String languageCode) {
        this(text, languageCode, fromPlainText(text));
    }

    public ParsedDocument {
        paragraphs = paragraphs == null ? List.of() : List.copyOf(paragraphs);
    }

    private static List<Paragraph> fromPlainText(String text) {
        if (text == null || text.isBlank()) return List.of();
        String[] values = text.split("\\R+");
        var result = new java.util.ArrayList<Paragraph>();
        for (String value : values) {
            String clean = value.strip();
            if (!clean.isBlank()) result.add(new Paragraph(result.size(), null, clean, null));
        }
        return result;
    }

    public record Paragraph(int index, Integer pageNumber, String text, String boundingBoxJson) {}
}
