import asyncio
import json
from functools import partial

import httpx
import pytest

from hiagent_api import chat_types, knowledgebase_types, tool_types, workflow_types
from hiagent_api.chat import ChatService
from hiagent_api.knowledgebase import KnowledgebaseService
from hiagent_api.tool import ToolService
from hiagent_api.workflow import WorkflowService


@pytest.fixture
def transport(monkeypatch):
    def install(handler):
        mock = httpx.MockTransport(handler)
        monkeypatch.setattr(httpx, "Client", partial(httpx.Client, transport=mock))
        monkeypatch.setattr(httpx, "AsyncClient", partial(httpx.AsyncClient, transport=mock))
    return install


@pytest.mark.parametrize("service", [ChatService, KnowledgebaseService, WorkflowService, ToolService])
@pytest.mark.parametrize("host", ["example.com", "example.com:8443", "[2001:db8::1]", "[2001:db8::1]:8443"])
def test_top_endpoint(service, host):
    info = service.get_service_info(f"https://{host}", "cn-north-1")
    assert (info.scheme, info.host) == ("https", host)


def test_query_sends_public_filters_and_reads_text_pdf_and_video(transport):
    requests = []
    text = dict(DatasetID="d", DatasetName="library", DocumentID="doc", DocumentName="notes",
                SegmentID="s", Content="text", Score=0.75)
    pdf = dict(text, OrientationContent={"Content": {"Content": "page", "Orientations": [
        {"PageNumber": 2, "Rects": [0, 0, 2, 4]}]}})
    video = dict(text, VideoAudioInfo={"FrameUrls": ["frame"]},
                 DocumentLabels=[{"Name": "speaker", "Description": "", "Type": 0, "Value": "Sam"}])

    def handler(request):
        assert request.url.params["Action"] == "Query"
        assert request.url.host == "example.com"
        requests.append(json.loads(request.content))
        payload = {"Results": [text]}
        if len(requests) == 2:
            payload.update(Results=[pdf, video], Metadata={"OriginalKeywords": "q", "Keywords": "new"},
                           ModelUsageInfo={"model": {"PromptTokens": 4, "CompletionTokens": 2, "TotalTokens": 6}})
        return httpx.Response(200, json={"Result": payload})

    transport(handler)
    service = KnowledgebaseService("https://example.com")
    base = dict(workspace_id="w", dataset_ids=["d"], keywords=["q"])
    legacy = service.query(knowledgebase_types.QueryRequest(**base))
    assert legacy.results[0].orientation_content is None
    assert legacy.metadata is None
    assert requests[0] == {"WorkspaceID": "w", "DatasetIds": ["d"], "Keywords": ["q"], "TopK": 5,
                           "ScoreThreshold": 0.5, "Expand": False, "ExpandNum": 1, "Type": 1,
                           "RetrievalSearchMethod": 0}
    req = knowledgebase_types.QueryRequest(
        **base, document_ids={"d": ["doc"]}, multimodal_query_urls=["img"], return_video_frames=True,
        enable_document_aggregate_sort=False, original_keywords=["orig"], metadata={"source": "app"},
        datasets_info=[{"dataset_id": "d", "metadata_filter": {"operator": 0, "expressions": [
            {"field": "speaker", "value": {"string_value": "Sam"}}]}}],
        rerank_model={"provider": "p", "name": "m", "id": "id"},
        rerank_weights={"vector_weight": 0.25, "keyword_weight": 0.75},
        user_info={"user_id": "u", "user_channel": "app"},
    )
    result = asyncio.run(service.aquery(req))
    assert requests[1] == {
        **requests[0], "DocumentIDs": {"d": ["doc"]}, "MultimodalQueryURLs": ["img"], "ReturnVideoFrames": True,
        "EnableDocumentAggregateSort": False, "OriginalKeywords": ["orig"], "Metadata": {"source": "app"},
        "DatasetsInfo": [{"DatasetID": "d", "MetadataFilter": {"Operator": 0, "Expressions": [
            {"Field": "speaker", "Value": {"StringValue": "Sam"}}]}}],
        "RerankModel": {"Provider": "p", "Name": "m", "Id": "id"},
        "RerankWeights": {"VectorWeight": 0.25, "KeywordWeight": 0.75},
        "UserInfo": {"UserID": "u", "UserChannel": "app"},
    }
    assert result.results[0].orientation_content.content.orientations[0].page_number == 2
    assert result.results[1].video_audio_info.frame_urls == ["frame"]
    assert result.results[1].document_labels[0].value == "Sam"
    assert result.metadata.keywords == "new"
    assert result.model_usage_info["model"].total_tokens == 6


def test_query_can_select_datasets_by_filtered_info_only():
    request = knowledgebase_types.QueryRequest(
        workspace_id="ws", keywords=["q"],
        datasets_info=[{"dataset_id": "d", "metadata_filter": {"expressions": []}}],
    ).model_dump(by_alias=True, exclude_none=True)
    assert "DatasetIds" not in request
    assert request["DatasetsInfo"] == [{"DatasetID": "d", "MetadataFilter": {"Expressions": []}}]


def test_qa_stream_continues_after_retrieval(transport):
    events = [
        {"event": "qa_retrieve", "workspace_id": "w", "dataset_ids": ["d"], "query": "q", "message_id": "m"},
        {"event": "qa_retrieve_end", "latency": 0.3, "docs": {"d": []}, "message_id": "m"},
        {"event": "message", "answer": "reply"},
    ]

    def handler(request):
        assert request.url == "https://app.example/api/chat_query_v2"
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"},
                              text="".join(f"data: {json.dumps(event)}\n\n" for event in events))

    transport(handler)
    service = ChatService()
    service.set_app_base_url("https://app.example/api")
    req = chat_types.ChatRequest(app_key="key", user_id="u", app_conversation_id="c", query="q", response_mode="streaming")

    async def collect():
        return [event async for event in service.achat_streaming("key", req)]

    for start, end, next_message in (list(service.chat_streaming("key", req)), asyncio.run(collect())):
        assert isinstance(start, chat_types.QARetrieveChatEvent)
        assert isinstance(end, chat_types.QARetrieveEndChatEvent)
        assert (end.latency, end.docs, next_message.answer) == (0.3, {"d": []}, "reply")


def test_archived_tool_schemas_and_configuration(transport):
    schema = {"Name": "value", "Type": 0}
    raw = '{"type":"object","properties":{}}'
    requests = []

    def handler(request):
        body = json.loads(request.content)
        if request.url.params["Action"] == "GetArchivedTool":
            payload = {"PluginID": "p", "Name": "tool", "Description": ""}
            if body["ID"] == "live":
                payload.update(InputSchemaJSON=raw, OutputSchemaJSON=raw)
            else:
                payload.update(InputSchema=schema, OutputSchema=schema)
        else:
            assert request.url.params["Action"] == "ExecArchivedTool"
            requests.append(body)
            payload = {"Success": True, "Reason": "", "Output": "{}"}
        return httpx.Response(200, json={"Result": payload})

    transport(handler)
    service = ToolService()
    old = service.get_archived_tool(tool_types.GetArchivedToolRequest(workspace_id="w", id="legacy"))
    assert old.input_schema.name == old.output_schema.name == "value"
    assert old.input_schema_json is None
    live = asyncio.run(service.aget_archived_tool(tool_types.GetArchivedToolRequest(workspace_id="w", id="live")))
    assert live.input_schema is None
    assert live.input_schema_json == live.output_schema_json == raw
    args = dict(workspace_id="w", plugin_id="p", tool_id="t", input_data="{}")
    assert service.exec_archived_tool(tool_types.ExecArchivedToolRequest(**args)).success
    assert asyncio.run(service.aexec_archived_tool(tool_types.ExecArchivedToolRequest(**args, config="auth"))).success
    assert requests == [{"WorkspaceID": "w", "PluginID": "p", "ToolID": "t", "InputData": "{}", "Config": config}
                        for config in ("", "auth")]


def test_workflow_graph_and_legacy_response():
    legacy = dict(Name="flow", Description="", Status="Published", RuntimeStatus="Init", Nodes=[])
    assert workflow_types.GetWorkflowResponse.model_validate(legacy).node_links is None
    node = dict(ID="1", FlowID="f", Type="Start", Name="Start", Code="start")
    flow = workflow_types.GetWorkflowResponse.model_validate({
        **legacy, "Nodes": [node], "Dirty": False, "Icon": "icon", "UpdateUser": "editor",
        "NodeLinks": [{"From": {"NodeCode": "start", "PortID": "out"}, "To": {"NodeCode": "end"}}],
    })
    assert flow.node_links[0].from_.node_code == flow.nodes[0].code == "start"
    assert flow.node_links[0].to.node_code == "end"
    assert (flow.dirty, flow.icon, flow.update_user) == (False, "icon", "editor")


@pytest.mark.parametrize("model", [workflow_types.RunWorkflowResponse, chat_types.SyncRunAppWorkflowResponse,
                                   chat_types.QueryRunAppProcessResponse])
def test_workflow_result_artifacts(model):
    base = {"runId": "r", "status": "success", "output": "{}"}
    assert model.model_validate(base).result_artifacts is None
    artifact = {"name": "note.txt", "content_type": "text/plain", "size_bytes": 8, "artifact_id": "a",
                "version_id": "v", "up_workspace_id": "w", "namespace": "n"}
    result = model.model_validate({**base, "result_artifacts": [artifact]})
    assert result.result_artifacts[0].model_dump(exclude_none=True) == artifact


def test_conversation_processing_and_message_artifacts():
    result = chat_types.GetConversationListResponse.model_validate({"ConversationList": [{}, {"IsProcessing": False}]})
    assert [c.is_processing for c in result.conversation_list] == [None, False]
    answer = {"TraceTruncated": False, "ArtifactManifest": {"Ready": True, "Items": [
        {"ArtifactID": "a", "VersionID": "v", "MIMEType": "text/plain", "SizeBytes": 8}]}}
    msg = {"AnswerInfo": answer, "OtherAnswers": [{}, {"ArtifactManifest": {"Ready": False, "Items": []}}]}
    detail = chat_types.GetMessageInfoResponse.model_validate({"MessageInfo": msg})
    history = chat_types.GetConversationMessageResponse.model_validate({"Messages": [msg]})
    for message in (detail.message_info, history.messages[0]):
        assert message.answer_info.trace_truncated is False
        manifest = message.answer_info.artifact_manifest
        assert manifest.ready and manifest.items[0].version_id == "v"
        assert message.other_answers[0].artifact_manifest is None
        assert message.other_answers[1].artifact_manifest.items == []


def test_stop_workflow_posts_run_id_and_preserves_error_response(transport):
    bodies = []

    def handler(request):
        assert request.method == "POST" and request.url.path == "/api/stop_run_app_workflow"
        assert request.headers["Apikey"] == "key"
        bodies.append(json.loads(request.content))
        if len(bodies) == 2:
            return httpx.Response(200, json={"ResponseMetadata": {"Error": {"Code": "AlreadyStopped"}}})
        return httpx.Response(200, json={})

    transport(handler)
    service = ChatService()
    service.set_app_base_url("https://app.example/api")
    req = chat_types.StopRunAppWorkflowRequest(user_id="u", run_id="r")
    assert isinstance(service.stop_run_app_workflow("key", req), chat_types.EmptyResponse)
    req.user_type = "IAM"
    error = asyncio.run(service.astop_run_app_workflow("key", req))
    assert error.response_metadata.error.code == "AlreadyStopped"
    assert bodies == [{"UserID": "u", "RunId": "r"}, {"UserID": "u", "RunId": "r", "UserType": "IAM"}]
