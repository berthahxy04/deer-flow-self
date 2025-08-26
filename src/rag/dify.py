# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import os
from typing import List, Optional
from urllib.parse import urlparse

import requests

from src.rag.retriever import Chunk, Document, Resource, Retriever


class DifyProvider(Retriever):
    """
    DifyProvider是一个使用Dify知识库进行文档检索的提供商。
    支持通过Dify API进行知识库查询和文档检索。
    """

    api_url: str
    api_key: str
    retrieval_size: int = 10
    score_threshold: float = 0.5
    rerank_model: Optional[str] = None

    def __init__(self):
        """
        初始化Dify提供商，从环境变量加载配置。
        
        Raises:
            ValueError: 当必需的环境变量未设置时抛出异常
        """
        api_url = os.getenv("DIFY_API_URL")
        if not api_url:
            raise ValueError("DIFY_API_URL is not set")
        self.api_url = api_url.rstrip('/')  # 移除末尾的斜杠

        api_key = os.getenv("DIFY_API_KEY")
        if not api_key:
            raise ValueError("DIFY_API_KEY is not set")
        self.api_key = api_key

        # 可选配置
        retrieval_size = os.getenv("DIFY_RETRIEVAL_SIZE")
        if retrieval_size:
            self.retrieval_size = int(retrieval_size)

        score_threshold = os.getenv("DIFY_SCORE_THRESHOLD")
        if score_threshold:
            self.score_threshold = float(score_threshold)

        self.rerank_model = os.getenv("DIFY_RERANK_MODEL")

    def query_relevant_documents(
        self, query: str, resources: list[Resource] = []
    ) -> list[Document]:
        """
        从Dify知识库查询相关文档。
        
        Args:
            query: 查询字符串
            resources: 资源列表，包含知识库ID信息
            
        Returns:
            相关文档列表
            
        Raises:
            Exception: 当API调用失败时抛出异常
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        # 从resources中提取知识库ID
        dataset_ids: list[str] = []
        for resource in resources:
            dataset_id = self._parse_dataset_id(resource.uri)
            if dataset_id:
                dataset_ids.append(dataset_id)

        all_documents = []
        
        # 如果没有指定知识库，则跳过检索
        if not dataset_ids:
            return all_documents

        # 对每个知识库分别进行检索
        for dataset_id in dataset_ids:
            # 构建请求payload，根据Dify官方文档格式
            payload = {
                "query": query,
                "retrieval_model": {
                    "search_method": "semantic_search",
                    "reranking_enable": bool(self.rerank_model),
                    "reranking_mode": None,
                    "reranking_model": {
                        "reranking_provider_name": "",
                        "reranking_model_name": ""
                    } if self.rerank_model else None,
                    "weights": None,
                    "top_k": self.retrieval_size,
                    "score_threshold_enabled": True,
                    "score_threshold": self.score_threshold
                }
            }

            # 如果配置了重排模型，则添加到请求中
            if self.rerank_model:
                payload["retrieval_model"]["reranking_model"] = {
                    "reranking_provider_name": "",
                    "reranking_model_name": self.rerank_model
                }

            # 发送API请求到特定知识库的检索端点
            response = requests.post(
                f"{self.api_url}/datasets/{dataset_id}/retrieve",
                headers=headers,
                json=payload
            )

            if response.status_code != 200:
                print(f"Warning: Failed to query dataset {dataset_id}: {response.text}")
                continue

            result = response.json()
            
            # 解析响应数据并添加到结果中
            documents = self._parse_response(result)
            all_documents.extend(documents)
        
        return all_documents

    def list_resources(self, query: str | None = None) -> list[Resource]:
        """
        列出Dify中的知识库资源。
        
        Args:
            query: 可选的查询字符串，用于过滤知识库
            
        Returns:
            资源列表
            
        Raises:
            Exception: 当API调用失败时抛出异常
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
        }

        # 根据官方文档，添加分页参数
        params = {
            "page": 1,
            "limit": 20
        }
        
        # Dify API不支持keyword参数，这里移除
        # 如果需要搜索功能，需要在客户端进行过滤

        resources = []
        
        # 获取所有页面的知识库列表
        while True:
            response = requests.get(
                f"{self.api_url}/datasets",
                headers=headers,
                params=params
            )

            if response.status_code != 200:
                raise Exception(f"Failed to list resources from Dify: {response.text}")

            result = response.json()
            
            # 解析知识库数据
            for item in result.get("data", []):
                # 如果有查询条件，进行客户端过滤
                if query and query.lower() not in item.get("name", "").lower():
                    continue
                    
                resource = Resource(
                    uri=f"dify://dataset/{item.get('id')}",
                    title=item.get("name", ""),
                    description=item.get("description", "")
                )
                resources.append(resource)
            
            # 检查是否还有更多页面
            if not result.get("has_more", False):
                break
                
            params["page"] += 1

        return resources

    def _parse_dataset_id(self, uri: str) -> str | None:
        """
        从URI中解析知识库ID。
        
        Args:
            uri: 资源URI，格式为 dify://dataset/{dataset_id}
            
        Returns:
            知识库ID，如果解析失败则返回None
        """
        try:
            parsed = urlparse(uri)
            if parsed.scheme != "dify":
                return None
            
            # 对于 dify://dataset/id 格式，netloc是dataset，path是/id
            if parsed.netloc == "dataset" and parsed.path:
                return parsed.path.strip('/')
            
            # 备用解析：如果是 dify:///dataset/id 格式
            path_parts = parsed.path.strip('/').split('/')
            if len(path_parts) >= 2 and path_parts[0] == "dataset":
                return path_parts[1]
        except Exception:
            pass
        return None

    def _parse_response(self, result: dict) -> list[Document]:
        """
        解析Dify API响应，转换为Document对象列表。
        
        Args:
            result: Dify API响应的JSON数据
            
        Returns:
            文档列表
        """
        documents = []
        
        # 根据Dify检索API响应格式解析数据
        # Dify检索API返回的是records列表
        for item in result.get("records", []):
            # 获取segment信息
            segment_info = item.get("segment", {})
            document_info = segment_info.get("document", {})
            
            # 创建文档对象
            doc = Document(
                id=document_info.get("id", ""),
                title=document_info.get("name", ""),
                url=None,  # Dify API通常不返回URL
                chunks=[]
            )
            
            # 添加文档块（检索到的片段）
            chunk = Chunk(
                content=segment_info.get("content", ""),
                similarity=item.get("score", 0.0)
            )
            doc.chunks.append(chunk)
            
            documents.append(doc)
        
        return documents