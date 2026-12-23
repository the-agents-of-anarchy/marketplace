import pytest
from scratch_machine import Machine, estafette_binary


@pytest.fixture
def machine(tmp_path):
    binary = estafette_binary()
    if binary is None:
        pytest.skip("no estafette binary stands")
    return Machine(tmp_path / "machine", binary)
