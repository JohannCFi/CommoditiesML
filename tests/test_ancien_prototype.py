import pytest

from gci import data


@pytest.mark.parametrize("source",["auto","real"])
def test_panne_signalee_sans_simulation(monkeypatch,source):
    def panne(_):
        raise ConnectionError("Archive inaccessible")
    def interdit(_):
        raise AssertionError("Une simulation ne doit pas démarrer après une panne.")
    monkeypatch.setattr(data,"fetch_real",panne)
    monkeypatch.setattr(data,"synthetic",interdit)
    with pytest.raises(ConnectionError):
        data.load_data(source,{"Corn":{}})
