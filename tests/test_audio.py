import numpy as np
from scipy.io import wavfile

from shazam_mvp.engine import SAMPLE_RATE, load_audio
from shazam_mvp.engine.audio import resample, to_mono_float


def test_int16_stereo_becomes_mono_float():
    x = np.array([[32767, 32767], [-32767, 0]], dtype=np.int16)
    out = to_mono_float(x)
    assert out.dtype == np.float32
    np.testing.assert_allclose(out, [1.0, -0.5], atol=1e-4)


def test_resample_changes_length_by_rate_ratio():
    x = np.zeros(44_100, dtype=np.float32)
    assert resample(x, 44_100).size == SAMPLE_RATE


def test_load_audio_reads_wav(tmp_path):
    path = tmp_path / "tone.wav"
    t = np.arange(22_050) / 22_050
    wavfile.write(path, 22_050, (0.5 * np.sin(2 * np.pi * 440 * t) * 32767).astype(np.int16))
    out = load_audio(path)
    assert out.size == SAMPLE_RATE  # 1 s of audio
    assert 0.4 < np.abs(out).max() < 0.6
