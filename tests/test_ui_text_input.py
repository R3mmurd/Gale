import unittest
from unittest import mock

import pygame

from gale.input_handler import (
    KEY_BACKSPACE,
    KEY_LEFT,
    KEY_RETURN,
    InputHandler,
    KeyboardData,
    TextInputData,
)
from gale.ui.text_input import TextInput


def text_input_data(text: str) -> TextInputData:
    return TextInputData(pygame.event.Event(pygame.TEXTINPUT, text=text))


def key_data(key: int, unicode: str = "") -> KeyboardData:
    return KeyboardData(
        pygame.event.Event(
            pygame.KEYDOWN, key=key, mod=pygame.KMOD_NONE, unicode=unicode
        )
    )


class TextInputTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.submitted = []
        self.text_input = TextInput(
            0,
            0,
            200,
            32,
            initial_text="ab",
            on_submit=lambda text: self.submitted.append(text),
        )

    def test_typing_appends_at_cursor(self) -> None:
        self.text_input.handle_key(key_data(pygame.K_c, "c"))
        self.assertEqual(self.text_input.text, "abc")
        self.assertEqual(self.text_input.cursor_index, 3)

    def test_backspace_removes_before_cursor(self) -> None:
        self.text_input.handle_key(key_data(KEY_BACKSPACE))
        self.assertEqual(self.text_input.text, "a")
        self.assertEqual(self.text_input.cursor_index, 1)

    def test_left_then_insert(self) -> None:
        self.text_input.handle_key(key_data(KEY_LEFT))
        self.text_input.handle_key(key_data(pygame.K_x, "x"))
        self.assertEqual(self.text_input.text, "axb")

    def test_max_length_is_enforced(self) -> None:
        self.text_input.max_length = 2
        self.text_input.handle_key(key_data(pygame.K_c, "c"))
        self.assertEqual(self.text_input.text, "ab")

    def test_enter_submits(self) -> None:
        self.text_input.handle_key(key_data(KEY_RETURN))
        self.assertEqual(self.submitted, ["ab"])

    def test_wants_raw_keyboard(self) -> None:
        self.assertTrue(self.text_input.wants_raw_keyboard)

    def test_handle_text_input_inserts_unicode_and_respects_max_length(self) -> None:
        self.text_input.max_length = 5
        self.text_input.handle_text_input(text_input_data("ñáé"))
        self.assertEqual(self.text_input.text, "abñáé")
        self.assertEqual(self.text_input.cursor_index, 5)

        self.text_input.handle_text_input(text_input_data("z"))
        self.assertEqual(self.text_input.text, "abñáé")

    def test_keydown_unicode_does_not_duplicate_after_text_input(self) -> None:
        self.text_input.handle_text_input(text_input_data("c"))
        self.text_input.handle_key(key_data(pygame.K_c, "c"))
        self.assertEqual(self.text_input.text, "abc")

        # Editing keys still work while receiving TEXTINPUT events.
        self.text_input.handle_key(key_data(KEY_BACKSPACE))
        self.assertEqual(self.text_input.text, "ab")

    def test_first_keydown_does_not_duplicate_when_text_input_action_is_bound(
        self,
    ) -> None:
        InputHandler.set_text_input_action("text_input")
        try:
            # In SDL2, KEYDOWN arrives before TEXTINPUT on the first keystroke.
            self.text_input.handle_key(key_data(pygame.K_c, "c"))
            self.text_input.handle_text_input(text_input_data("c"))
            self.assertEqual(self.text_input.text, "abc")
        finally:
            InputHandler.input_binding["text_input"] = {}

    def test_focus_and_blur_toggle_pygame_text_input(self) -> None:
        with mock.patch("pygame.key.start_text_input") as mock_start:
            with mock.patch("pygame.key.stop_text_input") as mock_stop:
                self.text_input.focused = True
                self.text_input.focused = True  # no-op when already focused
                mock_start.assert_called_once()
                mock_stop.assert_not_called()

                self.text_input.focused = False
                self.text_input.focused = False  # no-op when already blurred
                mock_stop.assert_called_once()


if __name__ == "__main__":
    unittest.main()
