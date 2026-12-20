# Copyright (c) 2024 Bytedance Ltd. and/or its affiliates
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
from typing import Optional

from pydantic import Field

from hiagent_api.base import BaseSchema


class FilterValue(BaseSchema):
    string_value: Optional[str] = Field(None, alias="StringValue")
    int_value: Optional[int] = Field(None, alias="IntValue")
    float_value: Optional[float] = Field(None, alias="FloatValue")
    bool_value: Optional[bool] = Field(None, alias="BoolValue")


class MetadataFilterComparison(BaseSchema):
    field: str = Field(alias="Field")
    comparator: Optional[int] = Field(None, alias="Comparator")
    value: Optional[FilterValue] = Field(None, alias="Value")


class MetadataFilterOperation(BaseSchema):
    operator: Optional[int] = Field(None, alias="Operator")
    expressions: Optional[list[MetadataFilterComparison]] = Field(None, alias="Expressions")


class DatasetFilterParam(BaseSchema):
    name: str = Field(alias="Name")
    value: str = Field(alias="Value")
    type: int = Field(alias="Type")


class DatasetInfo(BaseSchema):
    dataset_id: str = Field(alias="DatasetID")
    dataset_filter_params: Optional[list[DatasetFilterParam]] = Field(None, alias="DatasetFilterParams")
    metadata_filter: Optional[MetadataFilterOperation] = Field(None, alias="MetadataFilter")
    exclude_labels: Optional[list[str]] = Field(None, alias="ExcludeLabels")


class RerankModel(BaseSchema):
    provider: str = Field(alias="Provider")
    name: str = Field(alias="Name")
    id: Optional[str] = Field(None, alias="Id")
    credentials: Optional[dict[str, str]] = Field(None, alias="Credentials")
    metadata: Optional[dict[str, str]] = Field(None, alias="Metadata")


class RerankWeights(BaseSchema):
    vector_weight: float = Field(alias="VectorWeight")
    keyword_weight: float = Field(alias="KeywordWeight")


class UserInfo(BaseSchema):
    user_id: str = Field(alias="UserID")
    user_channel: str = Field(alias="UserChannel")


class QueryRequest(BaseSchema):
    document_ids: Optional[dict[str, list[str]]] = Field(None, serialization_alias="DocumentIDs")
    multimodal_query_urls: Optional[list[str]] = Field(None, serialization_alias="MultimodalQueryURLs")
    return_video_frames: Optional[bool] = Field(None, serialization_alias="ReturnVideoFrames")
    enable_document_aggregate_sort: Optional[bool] = Field(None, serialization_alias="EnableDocumentAggregateSort")
    datasets_info: Optional[list[DatasetInfo]] = Field(None, serialization_alias="DatasetsInfo")
    metadata: Optional[dict[str, str]] = Field(None, serialization_alias="Metadata")
    rerank_model: Optional[RerankModel] = Field(None, serialization_alias="RerankModel")
    rerank_weights: Optional[RerankWeights] = Field(None, serialization_alias="RerankWeights")
    user_info: Optional[UserInfo] = Field(None, serialization_alias="UserInfo")
    original_keywords: Optional[list[str]] = Field(None, serialization_alias="OriginalKeywords")

    workspace_id: str = Field(
        description="工作空间 id",
        serialization_alias="WorkspaceID",
    )
    dataset_ids: Optional[list[str]] = Field(
        default=None,
        description="知识库 id",
        serialization_alias="DatasetIds",
    )
    keywords: list[str] = Field(
        description="查询关键词",
        serialization_alias="Keywords",
    )
    top_k: int = Field(
        description="检索结果 top-k",
        serialization_alias="TopK",
        default=5,
    )
    score_threshold: float = Field(
        description="检索分数阈值",
        serialization_alias="ScoreThreshold",
        default=0.5,
    )
    rerank_id: Optional[str] = Field(
        default=None,
        description="rerank 模型的 id",
        serialization_alias="RerankID",
    )
    expand: bool = Field(
        default=False,
        description="膨胀系数开关",
        serialization_alias="Expand",
    )
    expand_num: int = Field(
        default=1,
        description="膨胀系数，默认为 1，最大为 3",
        serialization_alias="ExpandNum",
    )
    type: int = Field(
        default=1,
        description="检索类型，1-知识库，2-问答库，3-术语库",
        serialization_alias="Type",
    )
    retrieval_search_method: int = Field(
        default=0,
        description="检索方法, 0-语义，1-全文，2-混合",
        serialization_alias="RetrievalSearchMethod",
    )


class Orientation(BaseSchema):
    page_number: int = Field(validation_alias="PageNumber")
    rects: list[float] = Field(validation_alias="Rects")


class DocumentOrientationContentItem(BaseSchema):
    type: Optional[str] = Field(None, validation_alias="Type")
    content: str = Field(validation_alias="Content")
    orientations: Optional[list[Orientation]] = Field(None, validation_alias="Orientations")


class SegmentOrientationContent(BaseSchema):
    content: DocumentOrientationContentItem = Field(validation_alias="Content")
    height: Optional[float] = Field(None, validation_alias="Height")
    width: Optional[float] = Field(None, validation_alias="Width")
    total_page: Optional[int] = Field(None, validation_alias="TotalPage")


class ASRDetail(BaseSchema):
    text: Optional[str] = Field(None, validation_alias="Text")
    start: Optional[float] = Field(None, validation_alias="Start")
    end: Optional[float] = Field(None, validation_alias="End")
    speakers: Optional[list[str]] = Field(None, validation_alias="Speakers")


class VideoAudioInfo(BaseSchema):
    duration: Optional[float] = Field(None, validation_alias="Duration")
    raw_file_url: Optional[str] = Field(None, validation_alias="RawFileUrl")
    asr_file_url: Optional[str] = Field(None, validation_alias="AsrFileUrl")
    frame_urls: Optional[list[str]] = Field(None, validation_alias="FrameUrls")
    first_last_frame_urls: Optional[list[str]] = Field(None, validation_alias="FirstLastFrameUrls")
    speakers: Optional[list[str]] = Field(None, validation_alias="Speakers")
    asr_details: Optional[list[ASRDetail]] = Field(None, validation_alias="AsrDetails")
    start_time: Optional[float] = Field(None, validation_alias="StartTime")
    end_time: Optional[float] = Field(None, validation_alias="EndTime")


class DocumentLabel(BaseSchema):
    name: str = Field(validation_alias="Name")
    description: str = Field(validation_alias="Description")
    type: int = Field(validation_alias="Type")
    value: Optional[str] = Field(None, validation_alias="Value")
    overwrite: Optional[bool] = Field(None, validation_alias="Overwrite")
    enable_filter: Optional[bool] = Field(None, validation_alias="EnableFilter")


class Result(BaseSchema):
    orientation_content: Optional[SegmentOrientationContent] = Field(None, validation_alias="OrientationContent")
    video_audio_info: Optional[VideoAudioInfo] = Field(None, validation_alias="VideoAudioInfo")
    document_labels: Optional[list[DocumentLabel]] = Field(None, validation_alias="DocumentLabels")

    dataset_id: str = Field(
        description="知识库 id",
        validation_alias="DatasetID",
    )
    dataset_name: str = Field(
        description="知识库名称",
        validation_alias="DatasetName",
    )
    document_id: str = Field(
        description="文档 id",
        validation_alias="DocumentID",
    )
    document_name: str = Field(
        description="文档名称",
        validation_alias="DocumentName",
    )
    segment_id: str = Field(
        description="分段 id",
        validation_alias="SegmentID",
    )
    content: str = Field(
        description="检索结果",
        validation_alias="Content",
    )
    score: float = Field(
        description="检索得分",
        validation_alias="Score",
    )


class QueryMetadata(BaseSchema):
    original_keywords: str = Field(validation_alias="OriginalKeywords")
    keywords: str = Field(validation_alias="Keywords")
    metadata_filter: Optional[str] = Field(None, validation_alias="MetadataFilter")
    multimodal_query_urls: Optional[list[str]] = Field(None, validation_alias="MultimodalQueryURLs")


class UsageInfo(BaseSchema):
    prompt_tokens: int = Field(validation_alias="PromptTokens")
    completion_tokens: int = Field(validation_alias="CompletionTokens")
    total_tokens: int = Field(validation_alias="TotalTokens")


class QueryResponse(BaseSchema):
    metadata: Optional[QueryMetadata] = Field(None, validation_alias="Metadata")
    model_usage_info: Optional[dict[str, UsageInfo]] = Field(None, validation_alias="ModelUsageInfo")
    results: list[Result] = Field(
        description="检索结果",
        validation_alias="Results",
    )
