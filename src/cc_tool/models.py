from __future__ import annotations

import datetime
import enum

from pydantic import BaseModel, Field


class FileEntryType(enum.IntEnum):
    FOLDER = 0
    FILE = 1


class FileEntry(BaseModel):
    name: str
    type: FileEntryType = FileEntryType.FILE
    file_size: int = Field(alias="FileSize", default=0)
    create_timestamp: int = Field(alias="CreateTime", default=0)
    layer_height: float = Field(alias="LayerHeight", default=0)
    total_layers: int = Field(alias="TotalLayers", default=0)
    est_filament_length: float = Field(alias="EstFilamentLength", default=0)

    @property
    def is_folder(self) -> bool:
        return self.type == FileEntryType.FOLDER

    @property
    def create_time(self) -> datetime.datetime | None:
        return (
            datetime.datetime.fromtimestamp(self.create_timestamp)
            if self.create_timestamp
            else None
        )


class TaskStatus(enum.IntEnum):
    OTHER = 0
    COMPLETED = 1
    ERROR = 2
    STOPPED = 3


class TimeLapseStatus(enum.IntEnum):
    NOT_SHOT = 0
    EXISTS = 1
    DELETED = 2
    GENERATING = 3
    GENERATION_FAILED = 4


class TaskDetail(BaseModel):
    task_id: str = Field(alias="TaskId", default="")
    task_name: str = Field(alias="TaskName", default="")
    task_status: TaskStatus = Field(alias="TaskStatus", default=TaskStatus.OTHER)
    begin_timestamp: int = Field(alias="BeginTime", default=0)
    end_timestamp: int = Field(alias="EndTime", default=0)
    already_print_layer: int = Field(alias="AlreadyPrintLayer", default=0)
    thumbnail: str = Field(alias="Thumbnail", default="")
    md5: str = Field(alias="MD5", default="")
    current_layer_total_volume: float = Field(
        alias="CurrentLayerTalVolume",
        default=0.0,
    )
    timelapse_video_status: TimeLapseStatus = Field(
        alias="TimeLapseVideoStatus",
        default=TimeLapseStatus.NOT_SHOT,
    )
    timelapse_video_url: str = Field(alias="TimeLapseVideoUrl", default="")
    error_status_reason: int = Field(alias="ErrorStatusReason", default=0)

    @property
    def begin_time(self) -> datetime.datetime | None:
        return (
            datetime.datetime.fromtimestamp(self.begin_timestamp)
            if self.begin_timestamp
            else None
        )

    @property
    def end_time(self) -> datetime.datetime | None:
        return (
            datetime.datetime.fromtimestamp(self.end_timestamp)
            if self.end_timestamp
            else None
        )

    @property
    def duration(self) -> datetime.timedelta | None:
        if (
            self.begin_timestamp
            and self.end_timestamp
            and self.end_timestamp > self.begin_timestamp
        ):
            return datetime.timedelta(seconds=self.end_timestamp - self.begin_timestamp)
        return None
