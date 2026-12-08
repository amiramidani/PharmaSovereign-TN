import io
import wave
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken
from .models import StakeholderUser

@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class LocalVoiceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = StakeholderUser.objects.create_user(username="voice_local_test", role="NATIONAL_ADMIN")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + str(AccessToken.for_user(self.user)))
        self.url = "/api/v1/voice-transcription/"

    def audio(self):
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
            w.writeframes(b"\x00\x00" * 16000)
        return SimpleUploadedFile("test.wav", out.getvalue(), content_type="audio/wav")

    @patch.dict("os.environ", {"PHARMA_VOICE_LOCAL_ENABLED":"1"})
    @patch("requests.Session.post")
    def test_local_transcription(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"text":"فما نقص في الدواء؟"}
        r = self.client.post(self.url, {"audio":self.audio(), "consent":"yes"}, format="multipart")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["provider"], "whisper-derja-ct2-local")
        self.assertFalse(r.json()["action_executed"])
        self.assertEqual(post.call_args.args[0], "http://whisper-local:8080/inference")
        self.assertFalse(post.call_args.kwargs["allow_redirects"])

    @patch.dict("os.environ", {"PHARMA_VOICE_LOCAL_ENABLED":"1"})
    @patch("requests.Session.post")
    def test_consent_and_invalid_audio(self, post):
        self.assertEqual(self.client.post(self.url, {"audio":self.audio()}, format="multipart").status_code,400)
        self.assertEqual(self.client.post(self.url, {"audio":SimpleUploadedFile("bad.wav", b"x"*100), "consent":"yes"}, format="multipart").status_code,400)
        post.assert_not_called()

    @patch.dict("os.environ", {"PHARMA_VOICE_LOCAL_ENABLED":"0"})
    def test_disabled(self):
        self.assertEqual(self.client.post(self.url, {}, format="multipart").status_code,503)
