import base64
import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

from app.ai_service import analyze_medical_image, is_vision_model_configured
from app.config import settings
from app.main import _read_and_validate_image


class ImageAnalysisTests(unittest.IsolatedAsyncioTestCase):
    async def test_qwen_image_request_returns_structured_result(self):
        image_bytes = b"\x89PNG\r\n\x1a\nsynthetic-test-image"
        model_response = {
            "summary": "A simple test image was reviewed.",
            "observations": ["A colored shape is visible."],
            "possible_explanations": ["The image is a synthetic test graphic."],
            "uncertainty": "The image does not show enough detail for a medical assessment.",
            "limitations": ["This is not a clinical examination."],
            "first_aid_guidance": [],
            "recommended_next_steps": ["Consult a clinician if you have a health concern."],
            "emergency_warning_signs": [],
        }
        create_completion = AsyncMock(
            return_value=SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content=json.dumps(model_response))
                    )
                ]
            )
        )
        client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create_completion)
            )
        )

        with (
            patch.object(settings, "GROQ_VISION_MODEL", "qwen/qwen3.8-27b"),
            patch.object(settings, "GROQ_API_KEY", "unit-test-key"),
            patch("app.ai_service.AsyncGroq", return_value=client),
        ):
            result = await analyze_medical_image(
                image_bytes=image_bytes,
                content_type="image/png",
                symptoms="Test symptom description",
            )

        self.assertEqual(result["model"], "qwen/qwen3.8-27b")
        self.assertEqual(result["uncertainty"], model_response["uncertainty"])
        self.assertEqual(
            result["possible_explanations"], model_response["possible_explanations"]
        )
        self.assertEqual(result["emergency_warning_signs"], [])

        # The first call sends the image; a second one may translate the answer.
        request = create_completion.await_args_list[0].kwargs
        self.assertEqual(request["response_format"], {"type": "json_object"})
        self.assertIn("Test symptom description", request["messages"][1]["content"][0]["text"])
        self.assertEqual(
            request["messages"][1]["content"][1]["image_url"]["url"],
            "data:image/png;base64," + base64.b64encode(image_bytes).decode("ascii"),
        )

    def test_configured_qwen_model_is_recognized_as_vision_capable(self):
        with patch.object(settings, "GROQ_VISION_MODEL", "qwen/qwen3.8-27b"), patch.object(settings, "GROQ_API_KEY", "unit-test-key"):
            self.assertEqual(
                is_vision_model_configured(),
                (True, "qwen/qwen3.8-27b"),
            )

    async def test_image_content_must_match_declared_file_type(self):
        upload = UploadFile(
            filename="not-an-image.png",
            file=io.BytesIO(b"not a PNG"),
            headers=Headers({"content-type": "image/png"}),
        )

        with self.assertRaises(HTTPException) as raised:
            await _read_and_validate_image(upload)

        self.assertEqual(raised.exception.status_code, 400)
        self.assertIn("valid PNG image", raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
