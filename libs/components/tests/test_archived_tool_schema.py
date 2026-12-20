from unittest.mock import Mock

from hiagent_api.tool_types import GetArchivedToolResponse
from hiagent_components.tool import Tool


def test_live_tool_prefers_raw_schema():
    service = Mock()
    service.get_archived_tool.return_value = GetArchivedToolResponse.model_validate({
        "PluginID": "plugin", "Name": "lookup", "Description": "lookup",
        "InputSchemaJSON": '{"type":"object","required":["id"],"properties":{"id":{"type":"integer"}}}',
    })
    tool = Tool.init(service, "ws", "tool")
    assert tool.input_schema == {
        "type": "object", "required": ["id"], "properties": {"id": {"type": "integer"}},
    }
