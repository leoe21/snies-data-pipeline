import pytest

from src.pipeline import run_scheduler


def test_run_pipeline_job_success(monkeypatch):
    called = {"ok": False}

    def fake_run_pipeline_main():
        called["ok"] = True

    monkeypatch.setattr(run_scheduler, "run_pipeline_main", fake_run_pipeline_main)
    run_scheduler._run_pipeline_job()
    assert called["ok"] is True


def test_run_pipeline_job_translates_system_exit(monkeypatch):
    def fake_run_pipeline_main():
        raise SystemExit(1)

    monkeypatch.setattr(run_scheduler, "run_pipeline_main", fake_run_pipeline_main)

    with pytest.raises(RuntimeError, match="SystemExit"):
        run_scheduler._run_pipeline_job()


def test_build_scheduler_registers_expected_job():
    scheduler = run_scheduler._build_scheduler()
    jobs = scheduler.get_jobs()

    assert len(jobs) == 1
    assert jobs[0].id == "snies_semestral_pipeline"
