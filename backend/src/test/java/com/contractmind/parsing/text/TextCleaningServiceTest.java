package com.contractmind.parsing.text; import static org.assertj.core.api.Assertions.*; import org.junit.jupiter.api.Test;
class TextCleaningServiceTest { TextCleaningService s=new TextCleaningService();
 @Test void cleansWithoutRewritingContent(){assertThat(s.clean("  编号 A-01  \r\n\r\n\r\n金额：100.00 元\u200B  ")).isEqualTo("编号 A-01\n\n金额：100.00 元");}
 @Test void countsParagraphs(){assertThat(s.paragraphCount("甲\n\n乙\n丙")).isEqualTo(3);}
}
