package com.contractmind.parsing.text; import static org.assertj.core.api.Assertions.*; import org.junit.jupiter.api.Test;
class TextChunkingServiceTest { TextChunkingService s=new TextChunkingService();
 @Test void chunksLongTextWithinLimitAndKeepsOffsets(){String text=("第一条 金额100元，日期2026-01-01。\n").repeat(200); var chunks=s.chunk(text); assertThat(chunks).hasSizeGreaterThan(1); assertThat(chunks).allSatisfy(c->{assertThat(c.characterCount()).isLessThanOrEqualTo(2000);assertThat(c.endOffset()).isGreaterThan(c.startOffset());}); assertThat(chunks.get(1).startOffset()).isLessThan(chunks.get(0).endOffset());}
 @Test void emptyTextProducesNoChunks(){assertThat(s.chunk("  ")).isEmpty();}
}
