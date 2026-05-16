from __future__ import annotations

import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent))

from ingest_latest_x_gptimage2 import extract_prompt, reject_low_value_prompt  # noqa: E402
from prompt_cleaning import clean_social_prompt_shell, is_unrecoverable_social_caption  # noqa: E402


class PromptCleaningTests(unittest.TestCase):
    def test_extract_prompt_strips_chatgpt_arrow_shell(self) -> None:
        prompt, reason = extract_prompt(
            "GPT Image 2 on CHATGPT\n\n"
            "Prompt ⬇️\n"
            "Generate a clean, digital illustration of a full-art trading card."
        )

        self.assertEqual(
            prompt,
            "Generate a clean, digital illustration of a full-art trading card.",
        )
        self.assertIn(reason, {"marker", "whole_text_after_model_marker"})

    def test_extract_prompt_strips_chatgpt_semicolon_shell(self) -> None:
        prompt, _reason = extract_prompt(
            "GPT Image 2 on ChatGPT\n\n"
            "Prompt;\n\n"
            "Create a premium editorial-style wildlife infographic."
        )

        self.assertEqual(
            prompt,
            "Create a premium editorial-style wildlife infographic.",
        )

    def test_extract_prompt_keeps_json_prompt_value(self) -> None:
        prompt, _reason = extract_prompt(
            'GPT Image 2 on ChatGPT\n\n'
            '{ "prompt": "Vertical poster collage design, beige background.", '
            '"aspect_ratio": "2:3" }'
        )

        self.assertEqual(
            prompt,
            "Vertical poster collage design, beige background. Aspect ratio: 2:3.",
        )

    def test_rejects_shell_only_prompt_marker_without_body(self) -> None:
        reason = reject_low_value_prompt(
            "Just upload one portrait photo of yourself to generate the same style\n\nPrompt👇"
        )

        self.assertEqual(reason, "prompt_marker_without_body")

    def test_cleaning_strips_leading_pointer_only_line(self) -> None:
        prompt = clean_social_prompt_shell(
            "⬇️\nGenerate a clean, digital illustration of a full-art trading card."
        )

        self.assertEqual(
            prompt,
            "Generate a clean, digital illustration of a full-art trading card.",
        )

    def test_cleaning_strips_generic_social_handle_intro(self) -> None:
        prompt = clean_social_prompt_shell(
            "on @yapper_so\n\n"
            "Just upload a photo of your product and use the prompt below.\n\n"
            "Create a vibrant and eye-catching advertisement showcasing a product."
        )

        self.assertEqual(
            prompt,
            "Create a vibrant and eye-catching advertisement showcasing a product.",
        )

    def test_cleaning_extracts_gpt_image_2_comparison_section(self) -> None:
        prompt = clean_social_prompt_shell(
            "vs Midjourney v8.1\n\n"
            "Prompt 👇👇👇\n\n"
            "▸ GPT Image 2\n"
            "A medium shot of two young people standing at a nightclub bar counter.\n\n"
            "▸ MJ v8.1\n"
            "nightclub bar counter late night --ar 3:2"
        )

        self.assertEqual(
            prompt,
            "A medium shot of two young people standing at a nightclub bar counter.",
        )

    def test_cleaning_strips_exact_prompt_social_comparison(self) -> None:
        prompt = clean_social_prompt_shell(
            "GPT Image 2.0 just dropped.\n"
            "And it absolutely smokes Nano Banana 2.\n"
            "Here's the exact prompt:\n"
            '"Candid selfie of a young woman in a cozy bedroom."\n'
            "GPT Image 2.0 is on top.\n"
            "Nano Banana 2 is on the bottom.\n"
            "Try it yourself. You'll see.\n"
            "Repost to help your network."
        )

        self.assertEqual(
            prompt,
            "Candid selfie of a young woman in a cozy bedroom.",
        )

    def test_cleaning_strips_trailing_social_promo(self) -> None:
        prompt = clean_social_prompt_shell(
            "High-fashion Y2K-inspired editorial artwork featuring a stylish young East Asian woman.\n\n"
            "Made with GPT Image 2 on 👀\n\n"
            "🔗Available in\n"
            "#GPTimage2 #Y2K #PopcraftAI"
        )

        self.assertEqual(
            prompt,
            "High-fashion Y2K-inspired editorial artwork featuring a stylish young East Asian woman.",
        )

    def test_cleaning_preserves_prompt_internal_trailing_quote(self) -> None:
        prompt = clean_social_prompt_shell(
            'Make an image, write "{argument name="text" default="Welcome MR14"}"'
        )

        self.assertEqual(
            prompt,
            'Make an image, write "{argument name="text" default="Welcome MR14"}"',
        )

    def test_cleaning_strips_viral_intro_and_wrapping_quotes(self) -> None:
        prompt = clean_social_prompt_shell(
            'is going insanely viral right now.\n\n'
            '"Turn the attached image into a funny street caricature."'
        )

        self.assertEqual(
            prompt,
            "Turn the attached image into a funny street caricature.",
        )

    def test_cleaning_strips_viral_intro_with_curly_quote_wrapper(self) -> None:
        prompt = clean_social_prompt_shell(
            "is going insanely viral right now.\n\n"
            "“Create a surreal neo-romantic character artwork.“"
        )

        self.assertEqual(
            prompt,
            "Create a surreal neo-romantic character artwork.",
        )

    def test_cleaning_removes_standalone_prompt_labels_between_variants(self) -> None:
        prompt = clean_social_prompt_shell(
            "First poster prompt.\n\n"
            "Prompt:\n"
            "Second poster prompt."
        )

        self.assertEqual(
            prompt,
            "First poster prompt.\n\nSecond poster prompt.",
        )

    def test_detects_caption_without_recoverable_prompt(self) -> None:
        self.assertTrue(
            is_unrecoverable_social_caption(
                "Had a great friday with the @devfolio team.\n"
                "This was definitely real and not me trying GPT Image 2"
            )
        )

    def test_detects_prompt_missing_when_only_promised_in_comments(self) -> None:
        self.assertTrue(
            is_unrecoverable_social_caption(
                "Finally managed to suppress the fragmented rendering in GPT Image 2.\n"
                "I’ll drop the full negative prompt in the comments."
            )
        )

    def test_keeps_valid_prompt_with_social_media_context(self) -> None:
        self.assertFalse(
            is_unrecoverable_social_caption(
                "Create a cinematic social media campaign poster with a glowing X logo."
            )
        )

    def test_cleaning_strips_trailing_social_hashtags(self) -> None:
        prompt = clean_social_prompt_shell(
            "Create a luxury magazine cover portrait with macro-lens detail. #AIart #GPTImage2"
        )

        self.assertEqual(
            prompt,
            "Create a luxury magazine cover portrait with macro-lens detail.",
        )

    def test_cleaning_strips_trailing_handle_plus_social_hashtags(self) -> None:
        prompt = clean_social_prompt_shell(
            "Create a moody cinematic portrait with soft film grain.\n\n"
            "@itsPolloAI #PolloAI #PolloAICPP"
        )

        self.assertEqual(
            prompt,
            "Create a moody cinematic portrait with soft film grain.",
        )

    def test_cleaning_strips_paste_prompt_add_image_shell(self) -> None:
        prompt = clean_social_prompt_shell(
            "Paste my prompt Add your image\n\n"
            "Prompt 🔻\n\n"
            "Design a 4:5 conceptual engagement ring campaign poster."
        )

        self.assertEqual(
            prompt,
            "Design a 4:5 conceptual engagement ring campaign poster.",
        )

    def test_detects_prompt_below_comment_bait_without_body(self) -> None:
        self.assertTrue(
            is_unrecoverable_social_caption(
                "I asked Gemini to write a prompt for a city of my choice. "
                "prompt below↓ Give it a try and drop your results in the comments!"
            )
        )

    def test_detects_storyboard_caption_without_actual_prompt(self) -> None:
        self.assertTrue(
            is_unrecoverable_social_caption(
                "then I gave it Image prompt to create story board image with "
                "reference image of my character for my video and created an Image"
            )
        )

    def test_cleaning_keeps_color_hex_values(self) -> None:
        prompt = clean_social_prompt_shell(
            "Create a sketchnote card with background #F5F0E8 and accent #A8D8EA."
        )

        self.assertEqual(
            prompt,
            "Create a sketchnote card with background #F5F0E8 and accent #A8D8EA.",
        )


if __name__ == "__main__":
    unittest.main()
