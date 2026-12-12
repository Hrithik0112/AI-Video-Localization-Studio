import os
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

import requests

from studio.media import inspect_source
from studio.models import StudioError
from studio.store import database, job_directory, project_directory, report

API = "https://api.sync.so/v2"
MAX_DOWNLOAD = 100 * 1024 * 1024


def provider_data(response: requests.Response) -> dict:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def provider_failure(response: requests.Response, action: str) -> StudioError:
    messages = {
        401: "Check SYNC_API_KEY and restart the worker.",
        402: "Check the free generation allowance in the Sync dashboard.",
        403: "Check that the key has permission to read the account and run generations.",
        429: "Wait for any active Sync generation to finish and check your allowance.",
    }
    code = provider_data(response).get("errorCode")
    detail = f" ({code})" if isinstance(code, str) and len(code) < 100 else ""
    advice = messages.get(response.status_code, "Check the job or account in the Sync dashboard.")
    return StudioError(f"Sync {action} returned HTTP {response.status_code}{detail}. {advice}")


def submit(job, headers: dict[str, str]) -> str:
    account = requests.get(f"{API}/account", headers=headers, timeout=15)
    if not account.ok:
        raise provider_failure(account, "account check")
    data = provider_data(account)
    allowance = (data.get("freeAllowance") or {}).get("generations") or {}
    if data.get("billingModel") != "free" or data.get("plan", {}).get("id") != "free":
        raise StudioError("This studio only submits lip-sync jobs on verified free Sync plans.")
    remaining = allowance.get("remaining")
    if not isinstance(remaining, int) or remaining <= 0:
        raise StudioError("No free Sync generations are available. Check the Sync dashboard.")

    source = project_directory(job["project_id"]) / "source.mp4"
    audio = job_directory(job["dub_id"]) / "dub.wav"
    with source.open("rb") as video_file, audio.open("rb") as audio_file:
        with database(write=True) as db:
            db.execute("UPDATE jobs SET submission_started = 1 WHERE id = ?", (job["id"],))
        try:
            response = requests.post(
                f"{API}/generate",
                headers=headers | {"Idempotency-Key": job["id"]},
                data={"model": "sync-3", "options": '{"sync_mode":"cut_off"}'},
                files={
                    "video": ("source.mp4", video_file, "video/mp4"),
                    "audio": ("dub.wav", audio_file, "audio/wav"),
                },
                timeout=(10, 120),
            )
        except requests.RequestException as error:
            raise StudioError("Sync submission could not be confirmed. Check the dashboard before creating another job.") from error

    body = provider_data(response)
    provider_id = body.get("id") if response.ok else body.get("generationId")
    if isinstance(provider_id, str) and provider_id:
        with database(write=True) as db:
            db.execute("UPDATE jobs SET provider_job_id = ? WHERE id = ?", (provider_id, job["id"]))
        return provider_id
    if response.status_code in {400, 401, 402, 403, 404, 413, 422, 429}:
        with database(write=True) as db:
            db.execute("UPDATE jobs SET submission_started = 0 WHERE id = ?", (job["id"],))
    if not response.ok:
        raise provider_failure(response, "submission")
    raise StudioError("Sync did not return a job ID. Check the dashboard before creating another job.")


def download_video(url: str, target: Path, expected_ms: int) -> None:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username:
        raise StudioError("Sync returned an invalid media URL.")
    partial = target.with_name("pending.mp4")
    partial.unlink(missing_ok=True)
    try:
        with requests.get(url, stream=True, timeout=(10, 60), allow_redirects=False) as response:
            if response.status_code != 200:
                raise StudioError(f"Sync output could not be downloaded (HTTP {response.status_code}).")
            size = 0
            with partial.open("xb") as output:
                for chunk in response.iter_content(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_DOWNLOAD:
                        raise StudioError("The Sync output exceeds the 100 MB download limit.")
                    output.write(chunk)
        duration, _ = inspect_source(partial)
        if duration < expected_ms - 100:
            raise StudioError("Sync returned a shortened video. The original dubbed export is still available.")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


def run_sync(job, expected_ms: int) -> None:
    target = job_directory(job["id"]) / "synced.mp4"
    if target.is_file():
        return
    api_key = os.environ.get("SYNC_API_KEY")
    if not api_key:
        raise StudioError("Set SYNC_API_KEY on the worker and restart it to enable hosted lip-sync.")
    headers = {"x-api-key": api_key}
    provider_id = job["provider_job_id"]
    if not provider_id and job["submission_started"]:
        raise StudioError("An earlier submission could have used quota. Check the Sync dashboard before trying again.")

    report(job["id"], "lipsyncing", 10)
    try:
        provider_id = provider_id or submit(job, headers)
        report(job["id"], "lipsyncing", 35)
        deadline = time.monotonic() + 900
        while time.monotonic() < deadline:
            result = requests.get(f"{API}/generate/{quote(provider_id, safe='')}", headers=headers, timeout=20)
            if not result.ok:
                raise provider_failure(result, "status check")
            data = provider_data(result)
            status = data.get("status")
            if status == "COMPLETED" and isinstance(data.get("outputUrl"), str) and data["outputUrl"]:
                report(job["id"], "downloading", 85)
                target.parent.mkdir(parents=True, exist_ok=True)
                download_video(data["outputUrl"], target, expected_ms)
                return
            if status in {"FAILED", "REJECTED", "NO_OP"}:
                with database(write=True) as db:
                    db.execute("UPDATE jobs SET provider_terminal = 1 WHERE id = ?", (job["id"],))
                if status == "NO_OP":
                    raise StudioError("Sync did not detect mouth motion to change. The dubbed export is still available.")
                raise StudioError(f"Sync marked the job {status.lower()}. Check its details in the Sync dashboard.")
            if status not in {"PENDING", "PROCESSING"}:
                raise StudioError("Sync returned an unexpected state. Retry to check the existing job.")
            time.sleep(3)
    except requests.RequestException as error:
        raise StudioError("Sync is unreachable. Retry to check the account or resume the existing generation.") from error
    raise StudioError("Sync is still processing. Retry to resume polling the same generation.")
