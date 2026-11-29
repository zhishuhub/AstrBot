"""ShuXin: WeChat only accepts about 10 bot messages after each user message.

These tests cover the per-user send allowance in the weixin_oc adapter: stop
before WeChat refuses, report a definite refusal as "not sent", and keep the
count across restarts.
"""

import asyncio

import pytest

from astrbot.api.event import MessageChain
from astrbot.api.message_components import Plain
from astrbot.api.platform import MessageType
from astrbot.core.platform.message_session import MessageSession
from astrbot.core.platform.sources.weixin_oc.weixin_oc_adapter import (
    WeixinOCAdapter,
    WeixinOCSendRejected,
)

USER = "user@im.wechat"


class _FakeClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    async def request_json(self, method, path, **kwargs):
        self.calls += 1
        reply = self.replies.pop(0) if self.replies else {"ret": 0}
        if isinstance(reply, Exception):
            raise reply
        return reply


def _adapter(replies=(), send_counts=None):
    config = {
        "id": "weixin-test",
        "type": "weixin_oc",
        "weixin_oc_token": "token",
        "weixin_oc_context_tokens": {USER: "context-token"},
    }
    if send_counts is not None:
        config["weixin_oc_send_counts"] = send_counts
    adapter = WeixinOCAdapter(config, {}, asyncio.Queue())
    adapter.client = _FakeClient(replies)
    return adapter


async def _send(adapter):
    session = MessageSession("weixin-test", MessageType.FRIEND_MESSAGE, USER)
    await adapter.send_by_session(session, MessageChain([Plain("hi")]))


def test_stops_before_wechat_refuses_and_resets_when_user_speaks():
    async def scenario():
        adapter = _adapter()
        assert adapter.sends_left(USER) == 10
        for _ in range(7):
            await _send(adapter)
        assert adapter.sends_left(USER) == 3
        for _ in range(3):
            await _send(adapter)
        assert adapter.client.calls == 10
        assert adapter.proactive_send_window_open(USER) is False
        assert adapter.sends_left(USER) == 0
        with pytest.raises(WeixinOCSendRejected) as refused:
            await _send(adapter)
        assert refused.value.failure_code == "weixin_reply_window_exhausted"
        assert refused.value.delivery_not_sent is True
        assert adapter.client.calls == 10

        await adapter._handle_inbound_message(
            {
                "from_user_id": USER,
                "context_token": "context-token-2",
                "item_list": [{"type": 1, "text_item": {"text": "hello"}}],
            }
        )
        assert adapter.proactive_send_window_open(USER) is True
        await _send(adapter)
        assert adapter.client.calls == 11

    asyncio.run(scenario())


def test_ret_minus_two_is_not_sent_and_closes_the_window():
    async def scenario():
        adapter = _adapter(
            [{"ret": 0}, {"ret": -2, "errcode": 0, "errmsg": "prepare failed"}]
        )
        await _send(adapter)
        with pytest.raises(WeixinOCSendRejected) as refused:
            await _send(adapter)
        assert refused.value.failure_code == "weixin_send_rejected"
        assert adapter.proactive_send_window_open(USER) is False
        with pytest.raises(WeixinOCSendRejected):
            await _send(adapter)
        assert adapter.client.calls == 2

    asyncio.run(scenario())


def test_other_api_errors_are_not_sent_but_keep_the_window_open():
    async def scenario():
        adapter = _adapter([{"ret": -1, "errcode": 5, "errmsg": "bad request"}])
        with pytest.raises(WeixinOCSendRejected):
            await _send(adapter)
        assert adapter.proactive_send_window_open(USER) is True

    asyncio.run(scenario())


def test_network_errors_keep_an_unknown_outcome():
    async def scenario():
        adapter = _adapter([OSError("network down")])
        with pytest.raises(OSError):
            await _send(adapter)

    asyncio.run(scenario())


def test_send_counts_survive_a_restart():
    async def scenario():
        adapter = _adapter(send_counts={USER: 9})
        assert adapter.proactive_send_window_open(USER) is True
        await _send(adapter)
        assert adapter.proactive_send_window_open(USER) is False
        assert adapter._send_counts_dirty is True

    asyncio.run(scenario())


def test_window_is_closed_before_the_user_ever_wrote():
    async def scenario():
        adapter = _adapter()
        adapter._context_tokens = {}
        assert adapter.proactive_send_window_open(USER) is False
        assert adapter.sends_left(USER) == 0
        with pytest.raises(WeixinOCSendRejected) as refused:
            await _send(adapter)
        assert refused.value.failure_code == "weixin_context_token_missing"

    asyncio.run(scenario())
