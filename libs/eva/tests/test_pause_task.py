from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from hiagent_api.eva_types import EvaTaskStatus
from hiagent_eva.client import Client


def pause(monkeypatch, final_status):
    client = Client(
        endpoint="http://eva.example.test",
        ak="ak",
        sk="sk",
        workspace_id="workspace-id",
        app_id="app-id",
    )
    service = Mock()
    client.eva_service = service
    service.GetEvaTask.side_effect = [
        SimpleNamespace(TaskID="task-id"),
        SimpleNamespace(ResultTaskStatus=SimpleNamespace(Status=EvaTaskStatus.PAUSING)),
        SimpleNamespace(ResultTaskStatus=SimpleNamespace(Status=final_status)),
    ]
    monkeypatch.setattr("hiagent_eva.client.time.sleep", lambda _: None)
    client.pause_task("test")
    return service


def test_pause_waits_for_paused(monkeypatch):
    service = pause(monkeypatch, EvaTaskStatus.PAUSED)
    service.PauseEvaTask.assert_called_once()
    assert service.GetEvaTask.call_count == 3


@pytest.mark.parametrize(
    "status",
    [EvaTaskStatus.SUCCEED, EvaTaskStatus.PARTIAL_SUCCEED, EvaTaskStatus.FAILED],
)
def test_pause_reports_terminal_result(monkeypatch, status):
    with pytest.raises(RuntimeError, match=status.value):
        pause(monkeypatch, status)
