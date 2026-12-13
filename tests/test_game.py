import sys
import types
import unittest
from unittest import mock

import pygame

from gale.game import Game
from gale.input_handler import InputHandler


class RecordingGame(Game):
    def init(self) -> None:
        self.fixed_update_calls = 0
        self.update_calls = 0
        self.last_dt = None
        self.last_render_surface = None

    def fixed_update(self) -> None:
        self.fixed_update_calls += 1

    def update(self, dt: float) -> None:
        self.update_calls += 1
        self.last_dt = dt

    def render(self, surface: pygame.Surface) -> None:
        self.last_render_surface = surface


class GameTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.game = RecordingGame(fixed_timestep=1.0 / 60.0)

    def test_fixed_update_runs_as_many_times_as_the_accumulated_time_covers(
        self,
    ) -> None:
        self.game._Game__update(1.0 / 60.0 * 3.5)
        self.assertEqual(self.game.fixed_update_calls, 3)
        self.assertEqual(self.game.update_calls, 1)

    def test_fixed_update_does_not_run_before_a_full_timestep_accumulates(
        self,
    ) -> None:
        self.game._Game__update(1.0 / 60.0 * 0.5)
        self.assertEqual(self.game.fixed_update_calls, 0)
        self.assertEqual(self.game.update_calls, 1)

    def test_leftover_time_carries_over_between_calls(self) -> None:
        self.game._Game__update(1.0 / 60.0 * 0.5)
        self.game._Game__update(1.0 / 60.0 * 0.5)
        self.assertEqual(self.game.fixed_update_calls, 1)
        self.assertEqual(self.game.update_calls, 2)

    def test_zero_fixed_timestep_raises_instead_of_hanging(self) -> None:
        self.assertRaises(ValueError, RecordingGame, fixed_timestep=0)

    def test_negative_fixed_timestep_raises(self) -> None:
        self.assertRaises(ValueError, RecordingGame, fixed_timestep=-1.0 / 60.0)

    def test_dt_is_clamped_to_max_dt(self) -> None:
        game = RecordingGame(fixed_timestep=1.0 / 60.0, max_dt=0.1, max_fixed_steps=10)
        game._Game__update(5.0)
        self.assertAlmostEqual(game.last_dt, 0.1)

    def test_fixed_update_is_capped_at_max_fixed_steps_and_drops_backlog(self) -> None:
        game = RecordingGame(fixed_timestep=1.0 / 60.0, max_dt=1.0, max_fixed_steps=3)
        game._Game__update(0.5)
        self.assertEqual(game.fixed_update_calls, 3)

        # Excess accumulated time beyond max_fixed_steps was discarded, so a
        # sub-timestep frame immediately after must not fire leftover steps.
        game._Game__update(1.0 / 60.0 * 0.5)
        self.assertEqual(game.fixed_update_calls, 3)

    def test_non_positive_max_dt_raises(self) -> None:
        self.assertRaises(ValueError, RecordingGame, max_dt=0)
        self.assertRaises(ValueError, RecordingGame, max_dt=-0.1)

    def test_non_positive_max_fixed_steps_raises(self) -> None:
        self.assertRaises(ValueError, RecordingGame, max_fixed_steps=0)
        self.assertRaises(ValueError, RecordingGame, max_fixed_steps=-2)

    def test_render_draws_directly_to_screen_when_virtual_size_matches_screen(
        self,
    ) -> None:
        game = RecordingGame(window_width=320, window_height=240)
        with mock.patch("pygame.transform.scale") as mock_scale:
            game._Game__render()

        self.assertIs(game.last_render_surface, game.screen)
        mock_scale.assert_not_called()

    def test_render_uses_render_surface_and_scales_when_virtual_size_differs(
        self,
    ) -> None:
        game = RecordingGame(
            window_width=640,
            window_height=480,
            virtual_width=320,
            virtual_height=240,
        )
        with mock.patch(
            "pygame.transform.scale", wraps=pygame.transform.scale
        ) as mock_scale:
            game._Game__render()

        self.assertIs(game.last_render_surface, game.render_surface)
        mock_scale.assert_called_once_with(game.render_surface, (640, 480))

    def test_quit_unregisters_from_input_handler(self) -> None:
        self.assertIn(self.game, InputHandler.listeners)
        self.game.quit()
        self.assertNotIn(self.game, InputHandler.listeners)


class GameSettingsResolutionTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._had_settings_module = "settings" in sys.modules
        self._original_settings_module = sys.modules.get("settings")
        sys.modules.pop("settings", None)

    def tearDown(self) -> None:
        if self._had_settings_module:
            sys.modules["settings"] = self._original_settings_module
        else:
            sys.modules.pop("settings", None)

    def test_defaults_come_from_gale_conf_global_settings_without_a_project_settings_module(
        self,
    ) -> None:
        game = RecordingGame()
        self.assertEqual(game.window_width, 800)
        self.assertEqual(game.window_height, 600)
        self.assertEqual(game.virtual_width, 800)
        self.assertEqual(game.virtual_height, 600)
        self.assertEqual(game.fps, 60)
        self.assertAlmostEqual(game.fixed_timestep, 1.0 / 60.0)
        self.assertAlmostEqual(game.max_dt, 0.25)
        self.assertEqual(game.max_fixed_steps, 5)
        self.assertEqual(game.title, "Game")

    def test_project_settings_module_overrides_defaults(self) -> None:
        module = types.ModuleType("settings")
        module.TITLE = "My Game"
        module.WINDOW_WIDTH = 1280
        module.WINDOW_HEIGHT = 720
        module.VIRTUAL_WIDTH = 640
        module.MAX_DT = 0.1
        module.MAX_FIXED_STEPS = 3
        sys.modules["settings"] = module

        game = RecordingGame()
        self.assertEqual(game.title, "My Game")
        self.assertEqual(game.window_width, 1280)
        self.assertEqual(game.window_height, 720)
        self.assertEqual(game.virtual_width, 640)
        # VIRTUAL_HEIGHT wasn't overridden: falls back to window_height.
        self.assertEqual(game.virtual_height, 720)
        self.assertAlmostEqual(game.max_dt, 0.1)
        self.assertEqual(game.max_fixed_steps, 3)

    def test_explicit_constructor_argument_wins_over_settings(self) -> None:
        module = types.ModuleType("settings")
        module.WINDOW_WIDTH = 1280
        module.MAX_DT = 0.1
        module.MAX_FIXED_STEPS = 3
        sys.modules["settings"] = module

        game = RecordingGame(window_width=320, max_dt=0.5, max_fixed_steps=8)
        self.assertEqual(game.window_width, 320)
        self.assertAlmostEqual(game.max_dt, 0.5)
        self.assertEqual(game.max_fixed_steps, 8)


if __name__ == "__main__":
    unittest.main()
