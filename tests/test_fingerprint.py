import numpy as np

from shazam_mvp import synth
from shazam_mvp.engine import SAMPLE_RATE, fingerprint
from shazam_mvp.engine.fingerprint import pack_hash, unpack_hash


def test_pack_unpack_roundtrip():
    h = pack_hash(np.array([511]), np.array([3]), np.array([63]))[0]
    assert unpack_hash(int(h)) == (511, 3, 63)


def test_same_audio_gives_same_fingerprint(songs):
    a, b = fingerprint(songs[0]), fingerprint(songs[0])
    np.testing.assert_array_equal(a.hashes, b.hashes)
    np.testing.assert_array_equal(a.offsets, b.offsets)


def test_silence_has_no_hashes():
    assert len(fingerprint(np.zeros(SAMPLE_RATE * 3, dtype=np.float32))) == 0


def test_clip_hashes_mostly_appear_in_full_song(songs):
    full = set(fingerprint(songs[1]).hashes.tolist())
    part = fingerprint(synth.clip(songs[1], 10.0, 5.0)).hashes.tolist()
    shared = sum(h in full for h in part) / len(part)
    # The clip doesn't start on a frame boundary, so some peaks shift a bin;
    # random hashes from another song share well under 10%.
    assert shared > 0.3


def test_fingerprint_contains_no_audio(songs):
    fp = fingerprint(songs[2])
    assert fp.hashes.dtype == np.uint32 and fp.offsets.dtype == np.int32
    assert fp.hashes.nbytes + fp.offsets.nbytes < songs[2].nbytes
