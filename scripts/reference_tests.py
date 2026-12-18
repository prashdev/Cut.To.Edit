"""Regression tests for simple reference requests."""

import unittest
from unittest.mock import patch, Mock
from pathlib import Path
import numpy as np
from cuttoedit import auto_edit, director, server
from cuttoedit.engine import composition as geometry


class ReferenceTests(unittest.TestCase):
    def test_no_style_menu(self):
        with (
            patch.object(server, "_check_update", return_value={}),
            patch.object(server, "_profile", return_value={}),
        ):
            reply = server.begin_edit(reference=True)
            self.assertIn("auto_edit", reply)
            self.assertNotIn("show_styles", reply)
            self.assertIn("show_styles", server.begin_edit())

    def test_same_route_for_path_and_list(self):
        client = Mock()
        layout = (dict(panels=[{}, {}]), Path("ref.mp4"), None)
        with (
            patch.object(director, "layout", return_value=layout),
            patch.object(director, "run") as run,
        ):
            for raw in ["a.mp4", ["a.mp4"], ["a.mp4", "b.mp4"]]:
                auto_edit.reference_edit(
                    client, raw, "ref.mp4", True, "auto", None, None, None, None
                )
                self.assertEqual(run.call_args.args[1][0], "a.mp4")
            self.assertEqual(run.call_count, 3)
            client._study.assert_not_called()

    def test_speech_route(self):
        client = Mock()
        client._study.return_value = ("123", {"speech": {"talking_share": 0.9}}, {})
        with (
            patch.object(
                director,
                "layout",
                return_value=(dict(panels=[{}]), Path("ref.mp4"), None),
            ),
            patch.object(auto_edit, "run") as run,
        ):
            auto_edit.reference_edit(
                client, "a.mp4", "ref.mp4", True, "auto", None, None, None, None
            )
            run.assert_called_once()
            self.assertEqual(run.call_args.args[1], ["a.mp4"])

    def test_ignore_flash(self):
        im = np.zeros((640, 360, 3), np.uint8)
        im[60:580, 20:170] = 130
        im[60:580, 190:340] = 200
        flash = im.copy()
        flash[290:305, 190:340] = 0
        frames = [(0, im), (0.25, flash), (0.5, im), (0.75, im)]
        self.assertEqual(len(geometry.stable_layout(frames)[0]), 2)
        self.assertEqual(
            geometry.stable_layout([(0, im), (0.25, im * 0), (0.5, im * 0)])[0], []
        )

    def test_each_shot_in_short_sequence(self):
        moments = server._beats(dict(remake_of="abcd", cut_times=[0.3, 0.6]), [], 12)
        self.assertEqual(len(moments), 3)
