import numpy as np
from scipy.io import wavfile

from shazam_mvp import synth
from shazam_mvp.cli import main
from shazam_mvp.engine import SAMPLE_RATE


def _write(path, samples):
    wavfile.write(path, SAMPLE_RATE, (samples * 32767).astype(np.int16))


def test_add_then_identify(tmp_path, capsys, songs):
    db = str(tmp_path / "lib.db")
    _write(tmp_path / "song.wav", songs[6])
    _write(tmp_path / "clip.wav", synth.clip(songs[6], 9.0, 5.0))
    _write(tmp_path / "other.wav", synth.clip(synth.song(999), 9.0, 5.0))

    assert main(["add", str(tmp_path / "song.wav"), "--db", db, "--title", "Six", "--artist", "Gen"]) == 0
    assert main(["identify", str(tmp_path / "clip.wav"), "--db", db]) == 0
    assert "Gen - Six" in capsys.readouterr().out
    assert main(["identify", str(tmp_path / "other.wav"), "--db", db]) == 1
