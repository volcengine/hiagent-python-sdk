from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from hiagent_api.eva_types import EvaTaskStatus
from hiagent_eva.client import Client


@pytest.mark.parametrize(
    "status",
    [EvaTaskStatus.SUCCEED, EvaTaskStatus.PARTIAL_SUCCEED, EvaTaskStatus.FAILED, EvaTaskStatus.PAUSED],
)
def test_pause_stops_polling_at_a_terminal_status(status):
    client = Client(
        endpoint="http://eva.example.test",
        ak="ak",
        sk="sk",
        workspace_id="workspace-id",
        app_id="app-id",
    )
    service = client.eva_service = Mock()
    service.GetEvaTask.side_effect = [
        SimpleNamespace(TaskID="task-id"),
        SimpleNamespace(ResultTaskStatus=SimpleNamespace(Status=EvaTaskStatus.PAUSING)),
        SimpleNamespace(ResultTaskStatus=SimpleNamespace(Status=status)),
    ]

    with patch("hiagent_eva.client.time.sleep") as sleep:
        if status == EvaTaskStatus.PAUSED:
            assert client.pause_task("job") is None
        else:
            with pytest.raises(RuntimeError, match=status.value):
                client.pause_task("job")

    sleep.assert_called_once_with(1)
    service.PauseEvaTask.assert_called_once()
    request = service.PauseEvaTask.call_args.args[0]
    assert (request.WorkspaceID, request.TaskID) == ("workspace-id", "task-id")
    assert service.GetEvaTask.call_count == 3
