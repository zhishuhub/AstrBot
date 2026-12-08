# 修改说明（枢心）

本仓库是 [AstrBotDevs/AstrBot](https://github.com/AstrBotDevs/AstrBot) v4.29.4 的 fork，`zhishu` 分支是「枢心」桌面应用用的 AstrBot 本体，按 AGPL-3.0 公开。枢心的界面、插件和打包在桌面壳仓库（AstrBot-desktop 的 fork），说明见那边的 MODIFICATIONS.md。

改动：

- **个人微信适配器**（`astrbot/core/platform/sources/weixin_oc/weixin_oc_adapter.py`）
  - `get_client()`：陪伴插件靠它判断微信账号在不在线。
  - 每条消息事件带上 `event.bot`（连接对象），陪伴插件才会接手。
  - 语音消息：微信已经转好的文字按陪伴插件认的格式带上（`astrbot_stt_transcripts`），语音里说的事才能进记忆。
  - 每句话之后最多发 10 条：微信在用户上一句之后只让机器人发约 10 条，第 11 条返回 `ret=-2`。按用户记已发条数（存进配置，重启不丢），到 10 条不再调接口；`ret=-2` 也把这个人的窗口关上；用户一说话就清零。一条都没发出去时抛 `WeixinOCSendRejected`（带 `delivery_not_sent`、`failure_code`），调用方可以记成「没发出去」而不是「不知道」。新增 `proactive_send_window_open(user_id)` 给陪伴插件在写主动消息前判断。
  - 测试：`tests/test_weixin_oc_send_window.py`。
  - 微信那边登录过期（`errcode=-14`）时只清登录凭据，不清机器人账号编号（`account_id`，公开标识，不是凭据）：陪伴插件按它认是不是同一个微信号，原来清掉后它把每一轮都当「换了账号」拒绝，用户重新扫码前在枢心电脑窗口里聊也没人回。重新扫码会覆盖它。测试：`tests/test_weixin_oc_session_timeout.py`。
- **`ZHISHU_MANAGED_AI=1` 时**（枢心打包后由启动脚本打开）：启动时不再去 models.dev 拉模型资料（`core_lifecycle.py`），不再拉文转图服务列表（`utils/t2i/network_strategy.py`）。
