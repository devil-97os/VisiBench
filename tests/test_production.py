"""Production profile capability gates. No external requests or model downloads."""
from pathlib import Path

import pytest
from fastapi import HTTPException
from api import adaptation, inference, ml_runtime, studio
from visibench.evaluation.storage import shared_lock


def test_shared_lease(tmp_path):
    with shared_lock(tmp_path):
        with pytest.raises(FileExistsError):
            with shared_lock(tmp_path):
                pytest.fail("overlapping provider or GPU ownership")
    with shared_lock(tmp_path):
        pass


def test_missing_interpreter(tmp_path,monkeypatch):
    monkeypatch.setattr(ml_runtime,"ML",tmp_path/"missing")
    device,reason=ml_runtime.runtime()
    assert device is None and "application" in reason


def test_runtime_training_gates(monkeypatch):
    monkeypatch.setenv("VISIBENCH_FULL_APP","1")
    monkeypatch.setenv("VISIBENCH_RECORDED_PANEL","1")
    monkeypatch.setattr(ml_runtime,"runtime",lambda:("cpu","CPU inference"))
    assert not adaptation.runtime()["training"]
    monkeypatch.setattr(ml_runtime,"runtime",lambda:("cuda","CUDA acceleration"))
    assert adaptation.runtime()["training"]


def test_unavailable_rejected_before_job(monkeypatch):
    monkeypatch.setattr(studio,"catalog",lambda:[dict(key="smol",available=False,reason="No weights")])
    with pytest.raises(HTTPException) as error:
        studio.submit_eval(studio.Evaluation(models=["smol"],source="diagnostic",sample="fixture"))
    assert error.value.status_code==409 and error.value.detail=="No weights"
