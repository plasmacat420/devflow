"""Pydantic models for request/response schemas."""

from typing import Any

from pydantic import BaseModel


class RunPipelineRequest(BaseModel):
    custom_project: dict[str, Any] | None = None


class PipelineRunResponse(BaseModel):
    run_id: str


class StageStatusResponse(BaseModel):
    stage: str
    status: str


class RunSummary(BaseModel):
    id: str
    project_name: str
    status: str
    stage_statuses: dict[str, str]
    live_urls: dict[str, Any]
    started_at: str
    completed_at: str | None
    post_id: str | None


class LinkedInPostSummary(BaseModel):
    id: str
    run_id: str
    project_name: str
    post_text: str
    hashtags: list[str]
    screenshot_path: str | None
    status: str
    created_at: str | None
    approved_at: str | None
    posted_at: str | None
    post_url: str | None


class ApprovePostResponse(BaseModel):
    success: bool
    method: str | None = None
    post_url: str | None = None
    error: str | None = None


class UpdatePostRequest(BaseModel):
    post_text: str | None = None
    hashtags: list[str] | None = None
