from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from graphify.extract import extract, extract_gdscript


class GDScriptExtractionTest(unittest.TestCase):
    def test_inner_class_calls_resolve_within_their_scope(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            script = Path(temporary_directory) / "scope_example.gd"
            script.write_text(
                "extends Node\n\n"
                "class InnerData:\n"
                "\tfunc helper() -> void:\n"
                "\t\tpass\n\n"
                "\tfunc run() -> void:\n"
                "\t\thelper()\n\n"
                "func helper() -> void:\n"
                "\tpass\n",
                encoding="utf-8",
            )

            result = extract_gdscript(script)

            node_by_label = {node["label"]: node["id"] for node in result["nodes"]}
            calls = [edge for edge in result["edges"] if edge["relation"] == "calls"]
            self.assertIn(
                (node_by_label[".run()"], node_by_label[".helper()"]),
                {(edge["source"], edge["target"]) for edge in calls},
            )
            self.assertNotIn(
                (node_by_label[".run()"], node_by_label["helper()"]),
                {(edge["source"], edge["target"]) for edge in calls},
            )

    def test_cross_file_signal_connections_resolve_unique_signals(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = Path(temporary_directory)
            (project / "project.godot").write_text(
                "[application]\n", encoding="utf-8"
            )
            event_bus = project / "event_bus.gd"
            event_bus.write_text(
                "class_name EventBus\n"
                "extends Node\n\n"
                "signal enemy_killed\n",
                encoding="utf-8",
            )
            consumer = project / "consumer.gd"
            consumer.write_text(
                "extends Node\n\n"
                "func _ready() -> void:\n"
                "\tEventBus.enemy_killed.connect(_on_enemy_killed)\n\n"
                "func _on_enemy_killed() -> void:\n"
                "\tpass\n",
                encoding="utf-8",
            )

            result = extract([event_bus, consumer])

            signal_id = next(
                node["id"]
                for node in result["nodes"]
                if node["label"] == "enemy_killed(signal)"
            )
            callback_id = next(
                node["id"]
                for node in result["nodes"]
                if node["label"] == "_on_enemy_killed()"
            )
            self.assertIn(
                (signal_id, callback_id),
                {
                    (edge["source"], edge["target"])
                    for edge in result["edges"]
                    if edge["relation"] == "connected_to"
                },
            )


if __name__ == "__main__":
    unittest.main()
