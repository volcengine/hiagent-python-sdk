"""V1 Uploads service."""

from __future__ import annotations

from typing import Union

import httpx

from .._request import Action
from .._version import SERVER_VERSION, UP_VERSION
from ._helpers import from_dict
from .types import V1UploadBlob, V1UploadBlobParams, V1UploadFile, V1UploadFileParams


class UploadsService:
    def __init__(self, v1) -> None:
        self._v1 = v1

    def upload_file(
        self, params: Union[V1UploadFileParams, dict], body: bytes
    ) -> V1UploadFile:
        """Upload a file and pass the returned file_id to V1MessageFile for chat."""
        if isinstance(params, dict):
            params = V1UploadFileParams(**params)
        filename = (params.filename or "").strip().replace("\\", "/").rsplit("/", 1)[-1]
        if not filename:
            raise ValueError("hibot: upload filename is required")
        if body is None:
            raise ValueError("hibot: upload body is required")
        mime = (params.content_type or "").strip()
        requester = self._v1.requester
        form = httpx.Request(
            "POST",
            requester.config.endpoint,
            files={"file": (filename, body, "application/octet-stream")},
            data={"contentType": mime} if mime else {},
        )
        result = requester.do_raw_action(
            Action(
                self._v1.services.server,
                SERVER_VERSION,
                "UploadFile",
                path="/v1/files/upload",
                workspace_header=True,
            ),
            form.read(),
            form.headers["Content-Type"],
        )
        uploaded = from_dict(V1UploadFile, result)
        if not uploaded or not uploaded.file_id:
            raise ValueError("hibot: upload file response missing FileID")
        return uploaded

    def upload_blob(
        self,
        params: Union[V1UploadBlobParams, dict],
        body: bytes,
    ) -> V1UploadBlob:
        if isinstance(params, dict):
            params = V1UploadBlobParams(**params)
        if not params.filename:
            raise ValueError("hibot: upload filename is required")
        result = self._v1.requester.do_raw_action(
            Action(
                service=self._v1.services.up,
                version=UP_VERSION,
                action="UploadBlob",
            ),
            body or b"",
            params.content_type or "application/octet-stream",
            {"Filename": params.filename},
        )
        decoded = from_dict(V1UploadBlob, result) or V1UploadBlob()
        if not decoded.blob_id:
            raise ValueError("hibot: upload blob response missing BlobID")
        return decoded
