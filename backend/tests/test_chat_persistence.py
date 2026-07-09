"""Tests for chat persistence helpers."""

from app.agent.chat_persistence import (
    ChatStreamCollector,
    format_assistant_meta,
    format_solve_meta,
)


def test_format_solve_meta():
    assert format_solve_meta(2300) == "2.3 s"


def test_format_assistant_meta_with_usage():
    meta = format_assistant_meta(3200, "qwen3.6:27b", {"prompt_tokens_peak": 1500, "context_limit": 8192})
    assert meta == "3.2 s qwen3.6:27b 1500 / 8192"


def test_format_assistant_meta_without_usage():
    assert format_assistant_meta(1000, "model-x") == "1.0 s model-x"


def test_collector_builds_widget_metadata():
    collector = ChatStreamCollector()
    collector.on_event("token", {"content": "結果です"})
    collector.on_event(
        "widget",
        {"widget_payload": {"solution_type": "timeline"}, "duration_ms": 2500},
    )
    metadata = collector.build_metadata()
    assert metadata is not None
    assert metadata["widget_payload"] == {"solution_type": "timeline"}
    assert metadata["meta"] == "2.5 s"


def test_collector_replace_event():
    collector = ChatStreamCollector()
    collector.on_event("token", {"content": "途中の説明 39.24"})
    collector.on_event("replace", {"content": ""})
    collector.on_event("token", {"content": "最終回答 339.24"})
    assert collector.assistant_content == "最終回答 339.24"


def test_collector_builds_llm_metadata():
    collector = ChatStreamCollector()
    collector.on_event("token", {"content": "hello"})
    collector.on_event("usage", {"prompt_tokens_peak": 100, "context_limit": 8192})
    collector.on_event("done", {"duration_ms": 1500, "model": "test-model"})
    metadata = collector.build_metadata()
    assert metadata == {"meta": "1.5 s test-model 100 / 8192"}


def test_save_preview_message_metadata_shape():
    from unittest.mock import MagicMock, patch

    snapshot = {"tasks": [{"row_id": 1, "name": "A"}]}
    with patch("app.agent.chat_persistence.get_connection") as mock_gc:
        conn = MagicMock()
        mock_gc.return_value.__enter__.return_value = conn
        repo = MagicMock()
        with patch("app.agent.chat_persistence.ChatMessageRepository", return_value=repo):
            with patch("app.agent.chat_persistence.capture_input_snapshot", return_value=snapshot):
                from app.agent.chat_persistence import save_preview_message

                save_preview_message("sess-1", "routing.basic_vrp")
        repo.insert.assert_called_once()
        args = repo.insert.call_args
        assert args[0][0] == "sess-1"
        assert args[0][1] == "assistant"
        assert args[0][2] == ""
        metadata = args[1]["metadata"]
        assert metadata["message_kind"] == "preview"
        assert metadata["problem_schema_id"] == "routing.basic_vrp"
        assert metadata["solved"] is False
        assert metadata["preview_id"]
        assert metadata["input_snapshot"] == snapshot


def test_save_solve_result_message_marks_preview():
    from unittest.mock import MagicMock, patch

    snapshot = {"tasks": [{"row_id": 1}]}
    with patch("app.agent.chat_persistence.get_connection") as mock_gc:
        conn = MagicMock()
        mock_gc.return_value.__enter__.return_value = conn
        repo = MagicMock()
        with patch("app.agent.chat_persistence.ChatMessageRepository", return_value=repo):
            with patch("app.agent.chat_persistence.capture_input_snapshot", return_value=snapshot):
                from app.agent.chat_persistence import save_solve_result_message

                save_solve_result_message(
                    "sess-1",
                    "routing.basic_vrp",
                    "求解完了",
                    {"solution_type": "timeline"},
                    1200,
                )
        repo.insert.assert_called_once()
        metadata = repo.insert.call_args[1]["metadata"]
        assert metadata["widget_payload"] == {"solution_type": "timeline"}
        assert metadata["meta"] == "1.2 s"
        repo.mark_latest_unsolved_preview_solved.assert_called_once_with(
            "sess-1",
            input_snapshot=snapshot,
        )


def test_save_solve_result_message_creates_solved_preview_when_missing():
    from unittest.mock import MagicMock, patch

    snapshot = {"containers": [{"row_id": 1}], "box_types": [{"row_id": 1}]}
    with patch("app.agent.chat_persistence.get_connection") as mock_gc:
        conn = MagicMock()
        mock_gc.return_value.__enter__.return_value = conn
        repo = MagicMock()
        repo.mark_latest_unsolved_preview_solved.return_value = False
        with patch("app.agent.chat_persistence.ChatMessageRepository", return_value=repo):
            with patch("app.agent.chat_persistence.capture_input_snapshot", return_value=snapshot):
                from app.agent.chat_persistence import save_solve_result_message

                save_solve_result_message(
                    "sess-pack",
                    "packing.container_3d",
                    "求解完了",
                    {"solution_type": "packing_3d"},
                    31000,
                )
        assert repo.insert.call_count == 2
        preview_call = repo.insert.call_args_list[0]
        solve_call = repo.insert.call_args_list[1]
        preview_meta = preview_call[1]["metadata"]
        assert preview_meta["message_kind"] == "preview"
        assert preview_meta["problem_schema_id"] == "packing.container_3d"
        assert preview_meta["solved"] is True
        assert preview_meta["input_snapshot"] == snapshot
        solve_meta = solve_call[1]["metadata"]
        assert solve_meta["widget_payload"] == {"solution_type": "packing_3d"}
