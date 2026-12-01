"""Dependências compartilhadas dos routers."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import Depends, Request

from app.config import Settings
from app.sources import SourceRepository


def get_source(request: Request) -> SourceRepository:
    return cast(SourceRepository, request.app.state.source)


def get_settings_dep(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


SourceDep = Annotated[SourceRepository, Depends(get_source)]
SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
