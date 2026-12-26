from types import SimpleNamespace
from unittest.mock import Mock

from hiagent_api import eva_types
from hiagent_eva.client import Client


class CapturingEvaService:
    def __init__(self):
        self.request = None

    def CreateEvaTask(self, request):
        self.request = request
        return SimpleNamespace(TaskID="task-id")


def test_create_task_wraps_custom_app_configuration():
    client = Client(
        endpoint="http://eva.example.test",
        ak="ak",
        sk="sk",
        workspace_id="workspace-id",
        app_id="app-id",
    )
    service = CapturingEvaService()
    client.eva_service = service

    response = client.create_task(
        dataset_id="dataset-id",
        dataset_version_id="dataset-version-id",
        task_name="task-name",
        ruleset_id="ruleset-id",
        run_immediately=False,
    )

    assert response.TaskID == "task-id"
    assert service.request.Targets[0].TargetConfig == {
        "CustomAPPConfig": {
            "AppID": "app-id",
            "ModelAgentConfig": None,
        }
    }


def test_partial_inference_failure_keeps_submitted_rounds_distinct(monkeypatch):
    client = Client("http://eva.example.test", "ak", "sk", "workspace", "app")
    service = Mock()
    client.eva_service = service
    monkeypatch.setattr("hiagent_eva.client.time.sleep", lambda _: None)
    service.GetEvaTask.return_value = SimpleNamespace(
        TaskID="task",
        ResultTaskStatus=SimpleNamespace(Status=eva_types.EvaTaskStatus.SUCCEED),
    )
    service.ListColumns.return_value = SimpleNamespace(Columns=[])
    item = SimpleNamespace(DatasetCaseID="case", RepeatedData=[{}, {}])
    service.ListDatasetCases.side_effect = [
        SimpleNamespace(Items=[item]),
        SimpleNamespace(Items=[]),
    ]

    def infer(cases):
        # A malformed second result fails while wrapping the user's output.
        return [eva_types.InferenceResult(Content="first"), None]

    client.run_inference_and_evaluation("data", "version", "task", infer, "rules")

    request = service.ExecEvaTaskRowGroup.call_args.args[0]
    assert request.RowID == "case"
    first, second = request.TargetResults[0].Results
    assert (first.Round, first.Content, first.Status) == (
        1,
        "first",
        eva_types.EvaConversationStatus.SUCCEED,
    )
    assert (second.Round, second.Status) == (2, eva_types.EvaConversationStatus.FAILED)
