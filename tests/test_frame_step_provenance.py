import asyncio
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from rules.brain_context_builder import build_brain_context
from runtime.frame_memory import (
    schedule_interrupted_runtime_memory_update,
    summarize_runtime_memory_pending_turns,
)
from runtime.frame_memory_utils import (
    build_runtime_memory_snapshot,
    emit_runtime_memory_update,
    parse_runtime_memory_lines,
    rebuild_latest_runtime_memory_snapshot,
)
from runtime.memory_edit import apply_memory_value_edit
from runtime.runtime_context import RuntimeContext
from tests.helpers.memory import FakeLogger, FakeServiceClient
from utils import chat_log
from utils.session_restore import build_archived_session_restore_payload
from websocket.bootstrap import apply_session_bootstrap
from websocket.messages import process_message


class FrameStepProvenanceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.context = self.new_context("frame-source")

    @staticmethod
    def new_context(session_id):
        return RuntimeContext(
            None, SimpleNamespace(emit=AsyncMock()), FakeLogger(), {}, session_id=session_id,
        )

    async def commit(self, memory, *sources):
        self.context.runtime_memory = self.context.runtime_memory_stable = memory
        self.context.runtime_memory_updates += 1
        return await emit_runtime_memory_update(
            self.context, source_turns=[
                {"turn_id": turn_id, "conversation_step": step} for step, turn_id in sources
            ],
        )

    def brain(self, context=None):
        return build_brain_context(
            context=context or self.context, runtime_actions={"CAN_WEB_SEARCH": False},
        )

    @staticmethod
    def line(snapshot, key="server"):
        return next(line for line in snapshot["lines"] if line["key"] == key)

    async def test_creation_changes_reordering_and_replay(self):
        created = await self.commit("server: Frankfurt\nstatus: open", (8, "turn_000008"))
        original = self.line(created)
        self.assertRegex(self.brain(), r"server: Frankfurt \[ created: [^\]]+ ago \] \[ created_step: 8 \]")
        self.assertEqual(original["modified_step_sources"], [])

        first = await self.commit("status: open\nserver: Berlin", (35, "retry_000901"))
        self.assertIn("[ created_step: 8; modified_steps: 35 ]", self.brain())
        second = await self.commit("server: Oslo\nstatus: open", (71, "turn_000071"), (72, "user_retry_000072"))
        expected = [
            {"turn_ids": ["retry_000901"], "steps": [35], "steps_complete": True},
            {"turn_ids": ["turn_000071", "user_retry_000072"], "steps": [71, 72], "steps_complete": True},
        ]
        self.assertEqual(self.line(first)["modified_step_sources"], expected[:1])
        self.assertEqual(self.line(second)["modified_step_sources"], expected)
        self.assertIn("[ created_step: 8; modified_steps: 35, batch(71,72) ]", self.brain())

        reordered = await self.commit("status: open\nServer: Oslo", (73, "turn_000073"))
        for key, previous_key in (("Server", "server"), ("status", "status")):
            for field in ("created_at", "updated_at", "created_step_source", "modified_step_sources"):
                self.assertEqual(self.line(reordered, key)[field], self.line(second, previous_key)[field])
        # If recovery reapplies the same source batch with a different value,
        # it must still appear as only one recording event.
        replay = await self.commit("server: Paris\nstatus: open", (72, "user_retry_000999"))
        self.assertEqual(self.line(replay)["modified_step_sources"], expected)
        self.assertEqual(self.line(rebuild_latest_runtime_memory_snapshot(self.context))["modified_step_sources"], expected)

    async def test_deleted_key_is_recreated_and_partial_batch_stays_ambiguous(self):
        await self.commit("server: Berlin\nstatus: open", (8, "turn_000008"))
        await self.commit("status: open", (9, "turn_000009"))
        recreated = await self.commit("server: Berlin\nstatus: open", (10, "turn_000010"), (None, "turn_000999"))
        self.assertEqual(self.line(recreated)["modified_step_sources"], [])
        self.assertIn("[ created_step: batch(10,unknown) ]", self.brain())

    async def test_provenance_does_not_change_lifecycle_or_diff(self):
        self.context.runtime_memory_snapshot_datetime = datetime(2026, 1, 1, tzinfo=timezone.utc)
        first = await self.commit("server: Oslo", (1, "turn_000101"))
        self.context.runtime_memory_snapshot_datetime = datetime(2026, 1, 2, tzinfo=timezone.utc)
        case_edit = await self.commit("server: OSLO", (2, "turn_000102"))
        self.assertEqual(self.line(case_edit)["memory_lifecycle_status"], "created")
        self.assertEqual(self.line(case_edit)["value_status"], "same")
        self.assertEqual(self.line(case_edit)["created_at"], self.line(first)["created_at"])
        self.assertIn("[ created_step: 1; modified_steps: 2 ]", self.brain())

        await self.commit("server: Paris", (3, "turn_000103"))
        self.context.runtime_memory_snapshot_datetime = datetime(2026, 1, 3, tzinfo=timezone.utc)
        line = self.line(rebuild_latest_runtime_memory_snapshot(self.context))
        # Refresh still recalculates lifecycle against the preceding snapshot.
        self.assertTrue(line["updated_at"].startswith("2026-01-03"))
        self.assertEqual(line["memory_lifecycle_status"], "updated")
        self.assertIn("[ created_step: 1; modified_steps: 2, 3 ]", self.brain())

    async def test_manual_edit_and_refresh_keep_latest_field_history(self):
        await self.commit("server: Berlin\nstatus: open", (8, "turn_000008"))
        latest = await self.commit("server: Oslo\nstatus: closed", (35, "turn_000035"))
        edit = {
            "kind": "frame", "target": "server", "frame_id": latest["runtime_memory_id"],
            "expected_value": "Oslo", "value": "Paris [ created_step: 999 ]",
        }
        for _ in range(2):
            self.assertTrue((await apply_memory_value_edit(self.context, edit))["ok"])
        refreshed = rebuild_latest_runtime_memory_snapshot(self.context)
        self.assertIn("[ created_step: 8; modified_steps: 35, manual ]", self.brain())
        self.assertNotIn("999", self.context.runtime_memory)
        self.assertEqual(
            self.line(refreshed, "status")["modified_step_sources"],
            self.line(latest, "status")["modified_step_sources"],
        )
        self.context.runtime_memory = "server: mismatching value"
        self.assertNotIn("modified_steps:", self.brain().split("<FRAME_MEMORY_", 1)[1])

    async def test_legacy_origin_is_unknown_and_step_suffixes_are_stripped(self):
        self.context.runtime_memory = "server: Frankfurt"
        legacy = build_runtime_memory_snapshot(self.context, self.context.runtime_memory)
        line = self.line(legacy)
        del line["created_step_source"], line["modified_step_sources"]
        self.context.runtime_memory_snapshots = [legacy]
        unchanged = await self.commit("server: Frankfurt", (35, "turn_000035"))
        self.assertIsNone(self.line(unchanged)["created_step_source"])
        await self.commit("server: Oslo", (36, "turn_000036"))
        self.assertIn("[ created_step: unknown; modified_steps: 36 ]", self.brain())
        self.assertEqual(
            parse_runtime_memory_lines(
                "server: Oslo [ updated: 5m ago ] [ created_step: 8; modified_steps: 35, batch(71,72) ]"
            )[0]["value"],
            "Oslo",
        )
        for value in (
            "literal [created_step: 8]",
            "embedded [ created_step: 8 ] in prose",
            "literal [ created_step: not a step ]",
        ):
            self.assertEqual(parse_runtime_memory_lines(f"server: {value}")[0]["value"], value)
        await self.commit("unknown_source: legacy ID", (None, "turn_000900"))
        self.assertRegex(self.brain(), r"unknown_source: legacy ID .* \[ created_step: unknown \]")

    async def test_checkpoint_and_archive_round_trip(self):
        with tempfile.TemporaryDirectory() as directory, (
            patch.object(chat_log, "CHAT_LOG_ROOT", Path(directory))
        ), patch.object(chat_log.config, "ENABLE_RUNTIME_LOGS", True):
            chat_log.append_chat_log_entry(self.context, role="user", text="Remember the server.")
            await self.commit("server: Berlin", (8, "turn_000008"))
            latest = await self.commit("server: Oslo", (35, "turn_000035"))
            result = await apply_memory_value_edit(self.context, {
                "kind": "frame", "target": "server", "frame_id": latest["runtime_memory_id"],
                "expected_value": "Oslo", "value": "Paris",
            })
            self.assertTrue(result["ok"])
            latest = self.context.runtime_memory_snapshots[-1]
            event = json.loads(json.dumps(self.context.emitter.emit.call_args.args[0]))
            self.assertEqual(self.line(event["snapshot"]), self.line(latest))
            payload = build_archived_session_restore_payload(self.context.session_id, root=directory)
            restored = self.new_context("frame-restored")
            self.assertTrue(apply_session_bootstrap(restored, payload, resolved_from_disk=True))
            self.assertEqual(self.line(restored.runtime_memory_snapshots[-1]), self.line(latest))
            self.assertEqual(restored.runtime_memory, "server: Paris")
            self.assertIn("[ created_step: 8; modified_steps: 35, manual ]", self.brain(restored))

    async def test_uncommitted_summaries_leave_history_unchanged(self):
        snapshot = await self.commit("server: Berlin", (8, "turn_000008"))
        self.context.runtime_memory_pending_turns = [{"turn_id": "turn_000035", "conversation_step": 35}]
        for outcome in (
            {"choices": [{"message": {"content": "server: Oslo"}, "finish_reason": "length"}]},
            {"choices": [{"message": {"content": "server:"}}]},
        ):
            self.context.clients["service"] = object()
            with patch("runtime.frame_memory.ask_runtime_memory_batch_model", return_value=outcome):
                await summarize_runtime_memory_pending_turns(context=self.context)
            self.assertEqual(self.context.runtime_memory_snapshots, [snapshot])
        with patch("runtime.frame_memory.ask_runtime_memory_batch_model", side_effect=asyncio.CancelledError):
            with self.assertRaises(asyncio.CancelledError):
                await summarize_runtime_memory_pending_turns(context=self.context)
        self.assertEqual(self.context.runtime_memory_snapshots, [snapshot])

    async def test_service_and_lt_candidates_receive_clean_values(self):
        await self.commit("server: Berlin", (8, "turn_000008"))
        service = FakeServiceClient("server: Oslo [created_step: 8] [ created_step: 900 ]")
        self.context.clients["service"] = service
        self.context.runtime_memory_pending_turns = [{
            "turn_id": "turn_000035", "conversation_step": 35, "user_message": "Move to Oslo", "assistant_message": "Done.",
        }]
        with patch("runtime.memory_profile.collect_frame_candidates") as collect:
            await summarize_runtime_memory_pending_turns(context=self.context)
        snapshot = collect.call_args.args[1]
        self.assertEqual(self.line(snapshot)["value"], "Oslo [created_step: 8]")
        self.assertEqual(snapshot["raw_memory"], self.context.runtime_memory)
        self.assertEqual(self.context.runtime_memory_stable, self.context.runtime_memory)
        self.assertNotIn("900", self.context.runtime_memory)
        self.assertNotIn("created_step", service.calls[0]["user_prompt"])
        self.assertIn("[ created_step: 8; modified_steps: 35 ]", self.brain())

    async def test_user_steps_ignore_hidden_runs_retries_and_stops(self):
        await self.check_conversation_steps([(n, f"USER message {n}") for n in range(1, 5)])

    @unittest.skipUnless(os.environ.get("JIN_FRAME_CHALLENGE_INPUT"), "requires portable challenge input")
    async def test_exact_200_challenge_step_numbers(self):
        path = Path(os.environ["JIN_FRAME_CHALLENGE_INPUT"])
        steps = json.loads(path.read_text(encoding="utf-8"))["steps"]
        self.assertEqual([item["step"] for item in steps], list(range(1, 201)))
        await self.check_conversation_steps([(item["step"], item["text"]) for item in steps])

    async def check_conversation_steps(self, steps):
        context = self.context
        context.websocket = SimpleNamespace(send_json=AsyncMock(), query_params={})
        context.logger = SimpleNamespace(**{
            name: AsyncMock()
            for name in ("log", "log_system", "log_runtime", "log_user", "log_error")
        })
        context.runtime_turn_counter = 1000

        async def model(state, runtime):
            state.brain_response = "Deterministic reply."

        async def commit_pending(value):
            pending = context.runtime_memory_pending_turns.pop()
            snapshot = await self.commit(
                f"server: {value}", (pending.get("conversation_step"), pending["turn_id"]),
            )
            return pending, self.line(snapshot)

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(chat_log, "CHAT_LOG_ROOT", Path(directory)),
            patch.object(chat_log.config, "ENABLE_RUNTIME_LOGS", True),
            patch("websocket.messages.AgentRuntime", return_value=SimpleNamespace(run=model)),
            patch("websocket.messages.load_delayed_memory_by_tags", new=AsyncMock()),
            patch("websocket.messages.schedule_pending_update_lt_facts_actions"),
            patch("websocket.messages.emit_session_actions_update", new=AsyncMock()),
            patch("runtime.frame_memory.persist_pending_frame_update"),
            patch("runtime.frame_memory._start_runtime_memory_update_task"),
        ):
            for step, message in steps:
                if step == 2:
                    context.runtime_session_restore_priming = True
                    await process_message(context, {"type": "archived_session_resume"})
                    self.assertIsNone(context.runtime_current_conversation_step)
                    self.assertEqual(context.conversation_step, 1)
                    # Hidden FRAME work can still run. It has no USER step.
                    self.assertTrue(all(
                        "conversation_step" not in turn for turn in context.runtime_memory_pending_turns
                    ))
                    context.runtime_memory_pending_turns.clear()
                if step == 3:
                    with self.assertRaises(asyncio.CancelledError):
                        await process_message(context, {"text": message, "_interrupt_before_brain": True})
                    schedule_interrupted_runtime_memory_update(context=context)
                else:
                    await process_message(context, {"text": message})
                pending, line = await commit_pending(f"value-{step}")
                self.assertEqual(pending["conversation_step"], step)
                source = line["modified_step_sources"][-1] if step > 1 else line["created_step_source"]
                self.assertEqual(source["steps"], [step])
                if step == 1:
                    await process_message(context, {"type": "retry_last_response", "text": message})
                    retry, line = await commit_pending("replacement")
                    self.assertEqual(retry["conversation_step"], 1)
                    self.assertNotEqual(pending["turn_id"], retry["turn_id"])
                    self.assertEqual(line["modified_step_sources"], [])
            rows = [
                json.loads(line) for line in Path(context.runtime_chat_log_path).read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual(
                [(row["conversation_step"], row["text"]) for row in rows if row["role"] == "user"],
                steps,
            )
            tail = len(steps)
            self.assertIn(
                f"[ created_step: 1; modified_steps: {', '.join(str(n) for n in range(2, tail + 1))} ]",
                self.brain(),
            )
            payload = build_archived_session_restore_payload(context.session_id, root=directory)
            restored = self.new_context("step-restored")
            self.assertTrue(apply_session_bootstrap(restored, payload, resolved_from_disk=True))
            self.assertEqual(restored.conversation_step, tail)
