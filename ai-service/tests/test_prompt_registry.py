from app.llm.prompt_registry import get_prompt


def test_chat_prompt_forbids_fabricated_legal_authorities() -> None:
    prompt = get_prompt("chat_advice")

    assert prompt.version == "chat-advice-v2"
    assert "不得编造法律条文" in prompt.system
    assert "人工核验" in prompt.instruction
