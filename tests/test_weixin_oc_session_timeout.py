"""ShuXin: when WeChat expires the bot's login (errcode -14), drop the credentials but keep the
bot's public account id, so plugins still recognise the same account while the user scans again."""

import asyncio

from astrbot.core.platform.sources.weixin_oc.weixin_oc_adapter import WeixinOCAdapter


class _FakeClient:
    async def request_json(self, method, path, **kwargs):
        return {"ret": -14, "errcode": -14, "errmsg": "session timeout"}


def test_session_timeout_drops_login_but_keeps_account_id():
    async def scenario():
        adapter = WeixinOCAdapter(
            {
                "id": "weixin-test",
                "type": "weixin_oc",
                "weixin_oc_token": "token",
                "weixin_oc_account_id": "bot@im.bot",
                "weixin_oc_context_tokens": {"user@im.wechat": "context-token"},
            },
            {},
            asyncio.Queue(),
        )
        adapter.client = _FakeClient()
        await adapter._poll_inbound_updates()
        assert adapter.token is None
        assert adapter._context_tokens == {}
        assert adapter.account_id == "bot@im.bot"
        assert adapter.config["weixin_oc_token"] == ""
        assert adapter.config["weixin_oc_account_id"] == "bot@im.bot"

    asyncio.run(scenario())
