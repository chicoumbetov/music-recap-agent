import asyncio

from kit import load
from model import Tape
from radio import DemoVerifier


def test_two_real_inputs():
    for who in ('aya', 'tim'):
        rows = load(who)
        assert len(rows) > len({p.id for p in rows}) > 60


def test_simulator_offline():
    assert asyncio.run(Tape().next([], [])).name == 'chart'


def test_scopes_are_different():
    verifier = DemoVerifier()
    assert asyncio.run(verifier.verify_token('demo-duo')).scopes == ['duet:read']
    assert not asyncio.run(verifier.verify_token('demo-muted')).scopes
