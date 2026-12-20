import hashlib
import json
from email import policy
from email.parser import BytesParser

import hibot
import pytest


@pytest.mark.parametrize("mime", ["application/pdf", ""])
def test_uploaded_file_reaches_chat(client_factory, make_handler, mime):
    handler = make_handler(
        [
            {
                "FileID": "from-upload",
                "SizeBytes": 3,
                "Name": "a.pdf",
                "ContentType": mime,
            },
            {"Message": "ok"},
        ]
    )
    client = client_factory(
        handler,
        endpoint="https://example.test/proxy/",
        server_service="custom-server",
        product_code="product",
    )
    uploaded = client.v1.uploads.upload_file(
        hibot.V1UploadFileParams("dir/a.pdf", mime), b"\xff\x00x"
    )
    req = handler.calls[0]
    assert req.url.path == "/proxy/v1/files/upload"
    assert dict(req.url.params) == {
        "Action": "UploadFile",
        "Version": hibot.SERVER_VERSION,
    }
    assert req.headers["X-Top-Service"] == "custom-server"
    assert req.headers["X-Top-Workspace-Id"] == "ws-1"
    assert req.headers["X-Trace-Product-Code"] == "product"
    assert "/custom-server/request" in req.headers["Authorization"]
    assert req.headers["X-Content-Sha256"] == hashlib.sha256(req.content).hexdigest()
    form = BytesParser(policy=policy.default).parsebytes(
        f"Content-Type: {req.headers['Content-Type']}\r\n\r\n".encode() + req.content
    )
    parts = {
        p.get_param("name", header="content-disposition"): p for p in form.iter_parts()
    }
    assert set(parts) == ({"file", "contentType"} if mime else {"file"})
    assert parts["file"].get_filename() == "a.pdf"
    assert parts["file"].get_payload(decode=True) == b"\xff\x00x"
    if mime:
        assert parts["contentType"].get_payload(decode=True) == mime.encode()
    assert uploaded.size_bytes == 3
    assert uploaded.name == "a.pdf"
    assert uploaded.content_type == mime
    client.v1.sessions.chat(
        "session",
        hibot.V1SessionChatParams(
            agent_id="agent", files=[hibot.V1MessageFile(file_id=uploaded.file_id)]
        ),
    )
    assert json.loads(handler.calls[-1].content)["Files"] == [{"FileID": "from-upload"}]


def test_upload_errors(client_factory, make_handler, err_envelope):
    handler = make_handler()
    uploads = client_factory(handler).v1.uploads
    for name, body in [("  ", b""), ("a", None)]:
        with pytest.raises(ValueError):
            uploads.upload_file({"filename": name}, body)
    assert not handler.calls
    with pytest.raises(ValueError, match="FileID"):
        uploads.upload_file({"filename": "empty"}, b"")
    handler.replies.append(err_envelope("InvalidFile", "invalid"))
    with pytest.raises(hibot.APIError) as caught:
        uploads.upload_file({"filename": "empty"}, b"")
    assert caught.value.code == "InvalidFile"


@pytest.mark.parametrize(
    "key,attr,cls",
    [
        ("FeishuConfig", "feishu_config", hibot.V1FeishuChannelConfigParams),
        ("WeComConfig", "wecom_config", hibot.V1WeComChannelConfigParams),
    ],
)
def test_channel_vault_wire_values(client_factory, make_handler, key, attr, cls):
    handler = make_handler([{"ID": "ch"}])
    channels = client_factory(handler).v1.channels
    channels.create(
        hibot.V1ChannelNewParams("agent", "name", **{attr: cls(vault_id="v")})
    )
    assert json.loads(handler.calls[-1].content)["Payload"][key] == {"VaultID": "v"}
    for vault in [None, "another"]:
        channels.update(
            hibot.V1ChannelUpdateParams("ch", **{attr: cls(vault_id=vault)})
        )
        config = json.loads(handler.calls[-1].content)["Payload"][key]
        if vault is None:
            assert config == {}
        else:
            assert config == {"VaultID": vault}
    sent = len(handler.calls)
    for blank in ("", " \t", "\u3000"):
        params = {attr: cls(vault_id=blank)}
        with pytest.raises(ValueError, match="VaultID"):
            channels.create(hibot.V1ChannelNewParams("agent", "name", **params))
        with pytest.raises(ValueError, match="VaultID"):
            channels.update(hibot.V1ChannelUpdateParams("ch", **params))
    for identity in ("inline-id", ""):
        with pytest.raises(ValueError):
            channels.update(
                hibot.V1ChannelUpdateParams("ch", **{attr: cls(identity, vault_id="v")})
            )
    assert len(handler.calls) == sent


def test_partial_channel_config_update(client_factory, make_handler):
    handler = make_handler()
    channels = client_factory(handler).v1.channels
    for config, expected in [
        (hibot.V1FeishuChannelConfigParams(domain="lark"), {"Domain": "lark"}),
        (hibot.V1FeishuChannelConfigParams(app_secret=""), {"AppSecret": ""}),
        (
            hibot.V1FeishuChannelConfigParams("id", "secret"),
            {"AppID": "id", "AppSecret": "secret"},
        ),
    ]:
        channels.update(hibot.V1ChannelUpdateParams("ch", feishu_config=config))
        assert (
            json.loads(handler.calls[-1].content)["Payload"]["FeishuConfig"] == expected
        )


@pytest.mark.parametrize("flag", [None, False, True])
def test_agent_version_flag(client_factory, make_handler, flag):
    handler = make_handler([{"ID": "agent"}])
    agents = client_factory(handler).v1.agents
    agents.create(
        hibot.V1AgentNewParams(
            "name",
            hibot.V1ManagedAgentModelConfigParams("model"),
            env_id="env",
            skip_version_creation=flag,
        )
    )
    agents.update(hibot.V1AgentUpdateParams("agent", skip_version_creation=flag))
    for req in handler.calls:
        body = json.loads(req.content)
        if flag is None:
            assert "SkipVersionCreation" not in body
        else:
            assert body["SkipVersionCreation"] is flag
