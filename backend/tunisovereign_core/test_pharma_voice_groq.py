import io
import wave
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken
from .models import StakeholderUser, AgentLoopExecution, CustodyTransfer, OnChainZKReceipt

@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
@patch.dict("os.environ", {"PHARMA_VOICE_GROQ_ENABLED":"1", "PHARMA_VOICE_LOCAL_ENABLED":"0", "GROQ_API_KEY":"gsk_fake_test_only"})
class GroqVoiceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = StakeholderUser.objects.create_user(username="voice_groq_test", role="NATIONAL_ADMIN")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + str(AccessToken.for_user(self.user)))
        self.url = "/api/v1/voice-transcription/"
    def audio(self):
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
            w.writeframes(b"\x00\x00" * 16000)
        return SimpleUploadedFile("test.wav", out.getvalue(), content_type="audio/wav")
    def send(self, **overrides):
        payload = {"provider":"groq", "consent":"yes", "cloud_consent":"yes", "language":"ar", "audio":self.audio()}
        payload.update(overrides)
        return self.client.post(self.url, payload, format="multipart")
    @patch("requests.Session.post")
    def test_transcription_only(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"text":"فما نقص في الدواء في تونس؟"}
        before = tuple(m.objects.count() for m in (AgentLoopExecution,CustodyTransfer,OnChainZKReceipt))
        r = self.send()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["provider"], "groq-whisper-large-v3")
        self.assertFalse(r.json()["action_executed"])
        self.assertEqual(post.call_args.args[0], "https://api.groq.com/openai/v1/audio/transcriptions")
        self.assertEqual(post.call_args.kwargs["data"]["model"], "whisper-large-v3")
        self.assertEqual(post.call_args.kwargs["data"]["language"], "ar")
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        self.assertEqual(before, tuple(m.objects.count() for m in (AgentLoopExecution,CustodyTransfer,OnChainZKReceipt)))
    @patch("requests.Session.post")
    def test_no_consent_or_bad_input(self, post):
        self.assertEqual(self.send(cloud_consent="no").status_code,400)
        self.assertEqual(self.send(consent="no").status_code,400)
        self.assertEqual(self.send(language="invalid").status_code,400)
        self.assertEqual(self.send(audio=SimpleUploadedFile("bad.wav", b"x"*100)).status_code,400)
        post.assert_not_called()
    @patch("requests.Session.post")
    def test_unauthenticated(self, post):
        self.client.credentials()
        self.assertEqual(self.send().status_code,401)
        post.assert_not_called()
    @patch("requests.Session.post")
    def test_provider_failure(self, post):
        post.return_value.status_code = 429
        self.assertEqual(self.send().status_code,503)
    @patch("requests.Session.post")
    def test_disabled(self, post):
        with patch.dict("os.environ", {"PHARMA_VOICE_GROQ_ENABLED":"0"}):
            self.assertEqual(self.send().status_code,503)
        post.assert_not_called()
    @patch("requests.Session.post")
    def test_languages(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"text":"Demo"}
        for lang in ("fr", "en", "auto"):
            self.assertEqual(self.send(language=lang).status_code,200)
            self.assertEqual(post.call_args.kwargs["data"].get("language"), None if lang=="auto" else lang)
