"""Unified multi-repo engine adapter layer for VeriTrace DF."""

from .registry import build_combined_pipeline, list_upstream_repos

__all__ = ["build_combined_pipeline", "list_upstream_repos"]
