"""Read-only verification and authenticated local notification inbox."""
import hmac
import os
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.shortcuts import get_object_or_404
from agent.pharma_checkpoint import execution_thread_id, pharma_checkpoint_store
from contracts.pharma_blockchain_client import PharmaBlockchainClient
from .models import AgentLoopExecution, OnChainZKReceipt, AnomalyAndForecastEvent, PharmaNotification
from .permissions import IsNationalAdmin
from .api_rest import CanReadZKReceipts

class ReceiptVerificationView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, CanReadZKReceipts]
    def get(self, request, pk):
        receipt = get_object_or_404(OnChainZKReceipt, pk=pk)
        try:
            client = PharmaBlockchainClient()
            # Do not wait for unmined or absent historical transactions.
            client.w3.eth.get_transaction_receipt(receipt.tx_hash)
            data = client.verify_receipt(receipt.zk_commitment_hash, receipt.tx_hash)
            public = receipt.public_inputs_json or {}
            if (data["block_number"] != receipt.block_number or
                data["network_name"] != receipt.network_name or
                data["is_verified_on_chain"] is not True or
                ("chain_id" in public and public["chain_id"] != data["chain_id"]) or
                ("contract_address" in public and str(public["contract_address"]).lower() != data["contract_address"].lower())):
                raise ValueError("Receipt metadata mismatch")
        except Exception:
            return Response({"verified": False, "detail": "Receipt could not be verified against current local deployment."}, status=409)
        return Response({"verified": True, "receipt": data, "zk_proof_generated": False})

class OwnTraceView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    def get(self, request):
        user = request.user
        runs = AgentLoopExecution.objects.filter(parsed_intent_json__request_scope__user_id=str(user.pk)).order_by("-pk")[:30]
        rows = []
        for run in runs:
            scope = run.parsed_intent_json.get("request_scope", {})
            if (scope.get("role") != user.role or scope.get("governorate") != user.governorate or scope.get("pharmacy_node_id") != (str(user.pharmacy_node_id) if user.pharmacy_node_id else None)):
                continue
            stages = []
            persisted = False
            try:
                thread = execution_thread_id(user.pk, run.thread_id)
                with pharma_checkpoint_store() as saver:
                    saved = saver.get_tuple({"configurable": {"thread_id": thread}})
                    if saved:
                        stages = saved.checkpoint["channel_values"].get("trace", [])
                        stages = [s for s in stages if isinstance(s, str) and len(s) <= 80][:100]
                        persisted = True
            except Exception:
                pass
            rows.append({"id": run.pk, "intent": run.parsed_intent_json.get("intent"), "status": run.parsed_intent_json.get("processing_status"), "trace": stages, "checkpoint_found": persisted, "created_at": run.created_at.isoformat()})
        return Response(rows)

class NotificationInboxView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsNationalAdmin]
    def get(self, request):
        return Response(list(PharmaNotification.objects.order_by("-pk").values("event_key", "kind", "message", "created_at")[:100]))

class NotificationCallbackView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    def post(self, request):
        secret = os.environ.get("PHARMA_N8N_SECRET", "")
        supplied = request.headers.get("X-Pharma-Webhook-Key", "")
        if len(secret) < 32 or not hmac.compare_digest(secret.encode(), supplied.encode()):
            return Response({"detail": "Forbidden"}, status=403)
        if not isinstance(request.data, dict) or set(request.data) != {"kind", "id"}:
            return Response({"detail": "Invalid payload"}, status=400)
        kind, pk = request.data["kind"], request.data["id"]
        if type(pk) is not int or not 0 < pk < 2**63:
            return Response({"detail": "Invalid ID"}, status=400)
        if kind == "anomaly":
            event = get_object_or_404(AnomalyAndForecastEvent, pk=pk, severity="CRITICAL")
            if event.anomaly_type == "GEOGRAPHIC_DIVERSION":
                message = f"Tanbih: lot {event.batch_id}, incoherence geographique. Verification de garde requise."
            else:
                message = f"Tanbih: anomalie critique {event.anomaly_type}, lot {event.batch_id}. Verification requise."
        elif kind == "receipt":
            event = get_object_or_404(OnChainZKReceipt, pk=pk, is_verified_on_chain=True)
            message = f"Recu enregistre, bloc {event.block_number}: {event.tx_hash}. Verification blockchain disponible."
        else:
            return Response({"detail": "Invalid kind"}, status=400)
        notice, created = PharmaNotification.objects.get_or_create(event_key=f"{kind}:{pk}", defaults={"kind": kind, "message": message})
        return Response({"id": notice.pk, "created": created}, status=201 if created else 200)


class VoiceTranscriptionView(APIView):
    authentication_classes = [JWTAuthentication]
    from .pharma_darja_api import CanSubmitDarjaIntent
    from rest_framework.parsers import MultiPartParser
    permission_classes = [IsAuthenticated, CanSubmitDarjaIntent]
    parser_classes = [MultiPartParser]
    def post(self, request):
        provider = request.data.get("provider", "local")
        if provider not in ("local", "groq"):
            return Response({"detail": "Unsupported voice provider."}, status=400)
        if provider == "groq":
            key = os.environ.get("GROQ_API_KEY", "").strip()
            if os.environ.get("PHARMA_VOICE_GROQ_ENABLED") != "1" or not key:
                return Response({"detail": "Groq voice provider not configured."}, status=503)
            if request.data.get("cloud_consent") != "yes":
                return Response({"detail": "Explicit consent to external audio processing required."}, status=400)
            language = request.data.get("language", "ar")
            if language not in ("ar", "fr", "en", "auto"):
                return Response({"detail": "Unsupported audio language."}, status=400)
        elif os.environ.get("PHARMA_VOICE_LOCAL_ENABLED") != "1":
            return Response({"detail": "Local voice provider not configured."}, status=503)
        if request.data.get("consent") != "yes":
            return Response({"detail": "Explicit consent required for transcription."}, status=400)
        audio = request.FILES.get("audio")
        if not audio or not 44 <= audio.size <= 2_000_000:
            return Response({"detail": "WAV audio required, max 2 MB."}, status=400)
        import io
        import wave
        import requests
        raw = audio.read()
        try:
            with wave.open(io.BytesIO(raw), "rb") as wav:
                rate = wav.getframerate()
                frames = wav.getnframes()
                if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or rate != 16000 or not 0 < frames <= 30 * rate:
                    raise ValueError("Expected mono 16-bit PCM at 16 kHz, maximum 30 seconds")
                if len(wav.readframes(frames)) != frames * 2:
                    raise ValueError("Truncated audio")
        except (wave.Error, EOFError, ValueError, OSError):
            return Response({"detail": "Use valid mono 16 kHz WAV, maximum 30 seconds."}, status=400)
        try:
            with requests.Session() as session:
                session.trust_env = False
                if provider == "groq":
                    fields = {"model": "whisper-large-v3", "response_format": "json", "temperature": "0"}
                    if language != "auto":
                        fields["language"] = language
                    result = session.post(
                        "https://api.groq.com/openai/v1/audio/transcriptions",
                        headers={"Authorization": "Bearer " + key},
                        files={"file": ("demo.wav", raw, "audio/wav")},
                        data=fields, timeout=(5, 60), allow_redirects=False,
                    )
                else:
                    result = session.post(
                        "http://whisper-local:8080/inference",
                        files={"file": ("demo.wav", raw, "audio/wav")},
                        data={"response_format": "json", "language": "ar", "temperature": "0"},
                        timeout=(5, 100), allow_redirects=False,
                    )
                if result.status_code != 200:
                    raise ValueError("Transcription failed")
                transcript = result.json()["text"].strip()
                if not transcript or len(transcript) > 2000:
                    raise ValueError("Invalid transcript")
        except (requests.RequestException, ValueError, KeyError, AttributeError, TypeError):
            return Response({"detail": "Transcription unavailable. Use text input."}, status=503)
        return Response({"text": transcript, "provider": "groq-whisper-large-v3" if provider == "groq" else "whisper-derja-ct2-local", "action_executed": False})
