"""Social turns (greeting, thanks, ack, goodbye) use the small Responder prompt (TF31)."""

import asyncio
import json
from uuid import uuid4

import pytest

from app.clients.llm.base import LlmResult
from app.services.assistant import responder, social
from app.services.assistant.schemas import ChatRequest, Turn


class CapturingLlm:
    def __init__(self, sentences):
        self.sentences = sentences
        self.system = ""
        self.user = ""

    async def agenerate(self, system, user, schema):
        self.system, self.user = system, user
        return LlmResult(json.dumps({"sentences": self.sentences}), "fake", 150, 20)


def run_social(monkeypatch, message, move, sentences, history=None):
    llm = CapturingLlm(sentences)
    monkeypatch.setattr(responder, "get_role_llm", lambda role: llm)
    request = ChatRequest(conversation_id=uuid4(), message=message, history=history or [])
    answer = social.social_answer(move, place="", seed="s", history=request.history)
    usage: list[LlmResult] = []
    kept, _ = asyncio.run(responder.respond(request, answer, on_usage=usage.append))
    return kept, llm, usage


@pytest.mark.parametrize(
    ("message", "move"),
    [("hế lô", "greeting_intro"), ("cảm ơn nha", "thanks"), ("ok", "ack"), ("bye nhé", "goodbye")],
)
def test_social_move_uses_small_prompt_and_records_usage(monkeypatch, message, move):
    kept, llm, usage = run_social(monkeypatch, message, move, ["Chào bạn nha!"])
    assert kept == ["Chào bạn nha!"] and len(usage) == 1
    assert llm.system == responder.SOCIAL_PROMPT.read_text(encoding="utf-8")
    assert len(llm.system) < len(responder.PROMPT.read_text(encoding="utf-8")) / 5
    assert json.loads(llm.user)["move"] == move
    assert "facts" not in json.loads(llm.user)


def test_greeting_repeat_sends_times_greeted(monkeypatch):
    history = [Turn(role="user", text="hi"), Turn(role="user", text="hello")]
    _, llm, _ = run_social(monkeypatch, "hey", "greeting_repeat", ["Chào hoài vậy!"], history)
    assert json.loads(llm.user)["timesGreeted"] == 3


def test_pii_is_masked_in_social_payload(monkeypatch):
    history = [Turn(role="user", text="gọi 0987654321 nha")]
    _, llm, _ = run_social(monkeypatch, "chào, sđt mình 0912345678", "greeting", ["Chào!"], history)
    assert "0912345678" not in llm.user and "0987654321" not in llm.user


def test_verifier_still_blocks_invented_numbers(monkeypatch):
    kept, _, _ = run_social(
        monkeypatch, "cảm ơn nha", "thanks", ["Không có gì nè!", "Tặng bạn voucher 500k nha."]
    )
    assert kept == ["Không có gì nè!"]


def test_small_talk_and_identity_keep_full_prompt(monkeypatch):
    llm = CapturingLlm(["Mình là Tripi nè."])
    monkeypatch.setattr(responder, "get_role_llm", lambda role: llm)
    request = ChatRequest(conversation_id=uuid4(), message="bạn là ai")
    answer = social.social_answer("identity", place="", seed="s", history=[])
    asyncio.run(responder.respond(request, answer))
    assert llm.system == responder.PROMPT.read_text(encoding="utf-8")


def test_cut_social_output_keeps_pool_text(monkeypatch):
    class Cut(CapturingLlm):
        async def agenerate(self, system, user, schema):
            return LlmResult("{}", "fake", 1, 1, finish_reason="length")

    monkeypatch.setattr(responder, "get_role_llm", lambda role: Cut([]))
    request = ChatRequest(conversation_id=uuid4(), message="bye")
    answer = social.social_answer("goodbye", place="", seed="s", history=[])
    kept, _ = asyncio.run(responder.respond(request, answer))
    assert kept is None


def test_goodbye_move_and_pool():
    assert social.choose_move("goodbye", "bye nhé", []) == "goodbye"
    assert social.POOLS["goodbye"]
