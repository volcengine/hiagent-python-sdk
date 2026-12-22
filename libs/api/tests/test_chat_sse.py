import asyncio
import json

import httpx
import pytest

from hiagent_api.chat import ChatService
from hiagent_api.chat_types import (
    ChatAgainRequest,
    ChatContinueRequest,
    ChatEvent,
    ChatRequest,
    LongTermMemoryRetrieveChatEvent,
    LongTermMemoryRetrieveEndChatEvent,
    MessageCostChatEvent,
)


ENTRY_POINTS = [
    ("chat_streaming", "chat_query_v2", ChatRequest, {"query": "你好"}),
    ("chat_again", "query_again_v2", ChatAgainRequest, {}),
    ("chat_continue", "chat_continue", ChatContinueRequest, {"message_id": "msg"}),
]
REAL_COST = ('{"conversation_id":"c","created_at":1797914645,"event":"message_cost",'
             '"id":"m","input_tokens":0,"latency":21.988,"output_tokens":9289,'
             '"task_id":"m","total_tokens":9289}')
UNKNOWN = '{"event":"queue/started","queueId":"q"}'


def replay(method, route, request, body, asynchronous):
    def respond(http_request):
        assert http_request.url.path == f"/api/proxy/api/v1/{route}"
        return httpx.Response(200, text=body, headers={"Content-Type": "text/event-stream"})

    transport = httpx.MockTransport(respond)
    service = ChatService()
    service.set_app_base_url("https://app.invalid/api/proxy/api/v1")
    if not asynchronous:
        with httpx.Client(transport=transport) as service.http_client:
            return list(getattr(service, method)("test-key", request))

    async def collect():
        async with httpx.AsyncClient(transport=transport) as service.async_http_client:
            return [event async for event in getattr(service, f"a{method}")("test-key", request)]

    return asyncio.run(collect())


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("method,route,request_type,fields", ENTRY_POINTS)
def test_chat_delivers_business_frames_until_done(method, route, request_type, fields, asynchronous):
    body = "".join(f"event:text\ndata:{payload}\n\n" for payload in [
        '{"event":"message","answer":"你","stream_id":"m:agent-message"}',
        UNKNOWN,
        '{"event":"message_output_end","status":"completed"}',
        REAL_COST,
        '{"event":"message_end"}',
        "[DONE]",
        '{"event":"message","answer":"ignored"}',
    ])
    request = request_type.model_construct(user_id="u", app_conversation_id="c", **fields)
    events = replay(method, route, request, body, asynchronous)
    assert [event.event for event in events] == [
        "message", "queue/started", "message_output_end", "message_cost", "message_end",
    ]
    assert events[0].answer == "你"
    assert events[0].stream_id == "m:agent-message"
    assert type(events[1]) is ChatEvent
    assert events[1].raw_json == UNKNOWN
    assert "raw_json" not in events[1].model_dump()
    assert events[2].status == "completed"
    assert events[3].input_tokens == 0
    assert events[3].total_tokens == 9289
    assert events[3].start_time_first_resp is None


def test_chat_accepts_sparse_usage_and_memory_and_closes_at_eof():
    body = "".join(f"data:{payload}\n\n" for payload in [
        '{"event":"long_term_memory_retrieve","message_id":"m"}',
        '{"event":"long_term_memory_retrieve_end","message_id":"m","content":"recall","latency":0}',
        '{"event":"long_term_memory_retrieve_end","message_id":"m","answer":"legacy"}',
        '{"event":"message_cost","total_tokens":0}',
        '{"event":"message_cost"}',
        '{"event":"message_end"}',
    ])
    events = replay("chat_streaming", "chat_query_v2", ChatRequest.model_construct(), body, False)
    start, end, legacy, zero, absent, done = events
    assert isinstance(start, LongTermMemoryRetrieveChatEvent)
    assert start.query is None
    assert isinstance(end, LongTermMemoryRetrieveEndChatEvent)
    assert (end.answer, end.latency, json.loads(end.raw_json)["content"]) == ("recall", 0, "recall")
    assert (legacy.answer, legacy.latency) == ("legacy", None)
    assert isinstance(zero, MessageCostChatEvent)
    assert zero.total_tokens == 0
    assert (absent.total_tokens, absent.input_tokens, absent.output_tokens, absent.latency,
            absent.latency_first_resp) == (None, None, None, None, None)
    assert done.event == "message_end"


@pytest.mark.parametrize("payload,error", [("{", json.JSONDecodeError), ("null", ValueError), ("{}", ValueError)])
def test_bad_business_data_is_not_silently_dropped(payload, error):
    with pytest.raises(error):
        replay("chat_streaming", "chat_query_v2", ChatRequest.model_construct(),
               f"data:{payload}\n\n", False)
