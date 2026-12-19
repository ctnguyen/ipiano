import json
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pianokit.utilities.transcribe import transcribe


class TranscribeTests(unittest.TestCase):
    def test_mocked_model_serialization(self):
        model = Mock()
        model.transcribe.return_value = {"est_note_events": [
            dict(onset_time=.5, offset_time=.8, midi_note=64, velocity=90),
            dict(onset_time=0, offset_time=.25, midi_note=60, velocity=80),
        ]}
        module = SimpleNamespace(PianoTranscription=Mock(return_value=model), sample_rate=16000)
        with patch.dict(sys.modules, {"piano_transcription_inference": module}), \
                patch("pianokit.utilities.transcribe.load_audio", return_value="samples"):
            result = json.loads(json.dumps(transcribe("performance.mp4")))
        self.assertEqual(result, [
            dict(t=0, d=.25, p=60, velocity=80, hand=None, f=None),
            dict(t=.5, d=.3, p=64, velocity=90, hand=None, f=None),
        ])
        model.transcribe.assert_called_once_with("samples", None)
