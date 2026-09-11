import re


class OCRPostProcessor:
    def normalize(self, text: str) -> str:
        # Preserve contractual wording; remove only layout noise.
        text = text.replace("\r\n", "\n").replace("\u3000", " ")
        text = re.sub(r"(?<=[\u4e00-\u9fff]) +(?=[\u4e00-\u9fff])", "", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n[ \t]*\n+", "\n\n", text)
        return text.strip()
